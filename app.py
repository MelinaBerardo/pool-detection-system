from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import json
import os
from datetime import datetime
from core.pool_detecttion_system import PoolDetector
from core.detection_map_bloques import PoolMapScanner, calculate_bounding_box
from core.geo_processor import GeoProcessor
import config 
import threading
import time
import math
import pandas as pd
import requests
from flask import Response
from werkzeug.utils import secure_filename
import glob

app = Flask(__name__)
CORS(app)

# Variables globales
detector = None
scanner = None
geo_processor = None
current_scan_thread = None
scan_lock = threading.Lock()
FIXED_ZOOM = 19
FIXED_CONFIDENCE = 0.3
# Inicializar sistema automáticamente al arrancar
_system_initialized = False

@app.before_request
def initialize_system():
    """Inicializa el sistema automáticamente antes del primer request"""
    global detector, scanner, geo_processor, _system_initialized
    if not _system_initialized and scanner is None:
        print("🔄 Inicializando sistema automáticamente...")
        if init_system():
            _system_initialized = True
            print("✅ Sistema inicializado correctamente")
        else:
            print("⚠️ Advertencia: Sistema no pudo inicializarse completamente")

# Estado del sistema
system_state = {
    'detector_loaded': False,
    'project_name': None,
    'scanning': False,
    'current_block': None,
    'scan_progress': {
        'current_tile': 0,
        'total_tiles': 0,
        'percentage': 0,
        'pools_found': 0,
        'message': 'Listo para escanear',
        'finished': False
    }
}

def update_scan_progress_state(current, total, percentage, pools, message):
    """Callback para actualizar el estado de progreso del sistema."""
    global system_state
    system_state['scan_progress']['current_tile'] = current
    system_state['scan_progress']['total_tiles'] = total
    system_state['scan_progress']['percentage'] = percentage
    system_state['scan_progress']['pools_found'] = pools
    system_state['scan_progress']['message'] = message


def init_system(model_path="resultados/modelo_piscinas.pth", project_name="pool_detection_project"):
    """Inicializa el detector, el scanner y el procesador SIG de forma robusta."""
    global detector, scanner, geo_processor, system_state
    
    print(f"\n🚀 INICIANDO SISTEMA...")
    
    # 1. Inicialización de Detector y Scanner
    try:
        # Intentar cargar el modelo real
        if os.path.exists(model_path):
            print(f"✅ Cargando modelo ML desde: {model_path}")
            detector = PoolDetector()
            detector.load_model(model_path)
            system_state['detector_loaded'] = True
        else:
            print(f"⚠️ Modelo no encontrado en: {model_path}")
            print("⚠️ Usando DUMMY_DETECTOR (Modo prueba)")
            detector = "DUMMY_DETECTOR"
            system_state['detector_loaded'] = False
        
        # Inicializar SCANNER
        # IMPORTANTE: Al pasar project_name, el scanner intentará cargar 'project_name_blocks.json' automáticamente
        scanner = PoolMapScanner(detector, project_name=project_name, progress_callback=update_scan_progress_state)
        system_state['project_name'] = project_name
        print(f"✅ Scanner inicializado. Bloques cargados: {len(scanner.blocks_info)}")
        
    except Exception as e:
        print(f"❌ Error CRÍTICO inicializando Scanner: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    # 2. Inicialización del GeoProcessor (SIG)
    # Se permite que falle suavemente si no hay datos SIG
    try:
        data_path = os.path.join(config.BASE_DIR, 'data') 
        
        if os.path.isdir(data_path):
            geo_processor = GeoProcessor(data_dir=data_path) 
            
            if geo_processor.barrios_gdf is not None and not geo_processor.barrios_gdf.empty:
                print(f"✅ GeoProcessor (SIG) listo. {len(geo_processor.barrios_gdf)} barrios cargados.")
            else:
                print("⚠️ GeoProcessor activo pero sin datos de barrios válidos.")
        else:
             print(f"⚠️ Carpeta 'data' no encontrada. GeoProcessor desactivado.")
             geo_processor = None

    except Exception as e:
        print(f"⚠️ Advertencia SIG: {e}")
        geo_processor = None
        
    print(f"✅ Sistema listo para operar.\n")
    return True

@app.route('/')
def landing():
    """Página de selección de modo"""
    return render_template('landing.html')

# (Dashboard)
@app.route('/dashboard')
def dashboard():
    """Panel principal de escaneo"""
    return render_template('dashboard.html')

@app.route('/api/visualize/historical')
def historica():
    """Página de deteciones anteriores"""
    return render_template('historica.html')

@app.route('/api/data/historical-csv')
def get_historical_csv_data():
    """Lee el CSV y lo envía como texto plano."""
    csv_filename = "ultimos_datos_filtrados.csv"
    
    if not os.path.exists(csv_filename):
        return "lat,lon\n", 404  # Retornar un CSV vacío o error si no existe

    try:
        return send_file(csv_filename, mimetype='text/csv', as_attachment=False)
    except Exception as e:
        return f"Error leyendo CSV: {str(e)}", 500


@app.route('/api/system/status')
def system_status():
    """Estado general del sistema"""
    global scanner
    status = {
        'detector_loaded': system_state['detector_loaded'],
        'project_name': system_state['project_name'],
        'scanning': system_state['scanning'],
        'device': str(detector.device) if detector and hasattr(detector, 'device') else 'N/A',
        'scanner_initialized': scanner is not None
    }
    
    if scanner:
        summary = scanner.get_scan_summary()
        if summary:
            status['project_summary'] = summary
    
    return jsonify(status)

@app.route('/api/system/reinitialize', methods=['POST'])
def reinitialize_system():
    """Reinicializar el sistema manualmente"""
    global detector, scanner, geo_processor, _system_initialized
    
    try:
        # Resetear estado
        scanner = None
        detector = None
        geo_processor = None
        _system_initialized = False
        
        # Reinicializar
        if init_system():
            _system_initialized = True
            return jsonify({
                'success': True,
                'message': 'Sistema reinicializado correctamente'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'No se pudo reinicializar el sistema'
            }), 500
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': f'Error al reinicializar: {str(e)}'
        }), 500

# CONSTANTES DE RÍO CUARTO (Fijas)
RIO_CUARTO_CONFIG = {
    'lat_min': -33.1826559,
    'lat_max': -33.0664435,
    'lon_min': -64.4120181,
    'lon_max': -64.2951389,
    'blocks_x': 10,
    'blocks_y': 10,
    'zoom': 20
}

@app.route('/api/blocks/create', methods=['POST'])
def create_blocks():
    """Crear grilla fija de Río Cuarto (10x10)"""
    global scanner, _system_initialized
    
    if not scanner:
        if init_system():
            _system_initialized = True
        else:
            return jsonify({'error': 'Sistema no inicializado'}), 500
    
    try:
        print("📍 Generando grilla fija para Río Cuarto...")
        
        blocks = scanner.create_blocks(
            lat_min=RIO_CUARTO_CONFIG['lat_min'],
            lat_max=RIO_CUARTO_CONFIG['lat_max'],
            lon_min=RIO_CUARTO_CONFIG['lon_min'],
            lon_max=RIO_CUARTO_CONFIG['lon_max'],
            blocks_x=RIO_CUARTO_CONFIG['blocks_x'],
            blocks_y=RIO_CUARTO_CONFIG['blocks_y'],
            zoom=RIO_CUARTO_CONFIG['zoom'],
            save_blocks_info=True
        )
        
        return jsonify({
            'success': True,
            'total_blocks': len(blocks),
            'blocks': blocks,
            'message': f'Grilla de Río Cuarto generada ({len(blocks)} bloques)'
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Error al crear bloques: {str(e)}'}), 500
    
@app.route('/api/utils/calculate_bounds', methods=['POST'])
def calculate_bounds():
    """Calcular bounds desde centro y radio"""
    try:
        data = request.json
        center_lat = float(data.get('center_lat'))
        center_lon = float(data.get('center_lon'))
        radius_km = float(data.get('radius_km'))
        
        # 📌 LLAMADA A LA FUNCIÓN EXTERNA
        bounds = calculate_bounding_box(center_lat, center_lon, radius_km)
        
        print(f"📍 Bounds calculados desde centro ({center_lat}, {center_lon}) radio {radius_km}km.")

        return jsonify(bounds) 
        
    except ValueError as e:
        # Esto captura si el valor no es un número válido (ej: "abc")
        return jsonify({'error': f'Parámetro inválido: {str(e)}'}), 400
    except Exception as e:
        # Captura otros errores (ej: división por cero, aunque la función ya lo maneja)
        return jsonify({'error': f'Error interno al calcular límites: {str(e)}'}), 500

@app.route('/api/manzanas/list')
def list_manzanas():
    """Devuelve la lista de números de manzana (columna 'm')."""
    global geo_processor
    if geo_processor:
        manzanas = geo_processor.get_manzanas_list()
        return jsonify({'manzanas': manzanas, 'total': len(manzanas)})
    
    return jsonify({'manzanas': []})

@app.route('/api/manzanas/geojson')
def get_manzanas_geojson():
    """Devuelve la capa de manzanas en formato GeoJSON para mostrar en el mapa."""
    global geo_processor
    
    if geo_processor and geo_processor.manzanas_gdf is not None:
        try:
            # Obtener el GeoJSON del procesador
            geojson = geo_processor.get_manzanas_geojson()
            return jsonify(geojson)
        except Exception as e:
            return jsonify({'error': f'Error generando GeoJSON: {str(e)}'}), 500
    
    # Retornar GeoJSON vacío si no hay datos para evitar errores en el mapa
    return jsonify({
        'type': 'FeatureCollection',
        'features': []
    })

@app.route('/api/blocks/create-by-shape', methods=['POST'])
def create_blocks_by_shape():
    """
    Crea bloques INDIVIDUALES basados en una forma (Barrio o Manzana).
    Ahora genera un bloque por cada elemento seleccionado.
    """
    global geo_processor, scanner
    
    data = request.json
    selection_type = data.get('type', 'barrio') # 'barrio' o 'manzana'
    names = data.get('names', [])
    
    if not names:
        return jsonify({'error': 'Seleccione al menos un elemento'}), 400

    try:
        # 1. Obtener Geometría Filtrada (Barrio o Manzana)
        gdf = geo_processor._get_filtered_gdf(names, layer_type=selection_type)
        
        if gdf is None or gdf.empty:
            return jsonify({'error': f'{selection_type} no encontrado'}), 400
            
        if gdf.crs and gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(epsg=4326)
            
        # 2. Iterar sobre cada elemento para crear bloques individuales
        new_blocks = []
        block_id_counter = 1
        
        from shapely.geometry import mapping

        for index, row in gdf.iterrows():
            geom = row.geometry
            bounds = geom.bounds # (minx, miny, maxx, maxy)
            
            # Identificador para mostrar en la info (Nombre barrio o ID manzana)
            if selection_type == 'barrio':
                ref_name = row['NOMBRE'] if 'NOMBRE' in row else f"Barrio {block_id_counter}"
            else:
                ref_name = row['MANZANA_ID'] if 'MANZANA_ID' in row else f"Mz {block_id_counter}"

            # Crear diccionario del bloque
            block = {
                'block_id': block_id_counter,
                'row': 0, 'col': 0, # No aplica grilla regular
                'lat_min': bounds[1],
                'lat_max': bounds[3],
                'lon_min': bounds[0],
                'lon_max': bounds[2],
                'center_lat': (bounds[1] + bounds[3]) / 2,
                'center_lon': (bounds[0] + bounds[2]) / 2,
                'status': 'pending',
                'created_timestamp': datetime.now().isoformat(),
                'pools_found': 0,
                'geometry': mapping(geom), # Guardamos la forma exacta para filtro fino
                'area_km2': 0,
                'description': str(ref_name) # Campo extra util para debug
            }
            
            # Calcular tiles necesarios para ESTE bloque específico
            min_x, min_y = scanner.deg2num(block['lat_max'], block['lon_min'], FIXED_ZOOM)
            max_x, max_y = scanner.deg2num(block['lat_min'], block['lon_max'], FIXED_ZOOM)
            total_tiles = (abs(max_x - min_x) + 1) * (abs(max_y - min_y) + 1)
            
            block['total_tiles'] = total_tiles
            block['estimated_time_minutes'] = (total_tiles * 0.3) / 60
            
            new_blocks.append(block)
            block_id_counter += 1

        # Guardar la lista de bloques generados
        scanner.blocks_info = new_blocks
        scanner.save_blocks_info()
        
        return jsonify({
            'success': True, 
            'total_blocks': len(new_blocks), 
            'blocks': new_blocks,
            'message': f'Se crearon {len(new_blocks)} bloques individuales.'
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/blocks/list')
def list_blocks():
    """Listar todos los bloques del proyecto"""
    if not scanner:
        return jsonify({'error': 'Sistema no inicializado'}), 500
    
    if not scanner.blocks_info:
        return jsonify({
            'blocks': [],
            'message': 'No hay bloques creados'
        })
    
    summary = scanner.get_scan_summary()
    
    return jsonify({
        'blocks': scanner.blocks_info,
        'summary': summary,
        'project_name': scanner.project_name
    })

@app.route('/api/blocks/<int:block_id>/info')
def block_info(block_id):
    """Información detallada de un bloque específico"""
    if not scanner or not scanner.blocks_info:
        return jsonify({'error': 'No hay bloques disponibles'}), 404
    
    if block_id < 1 or block_id > len(scanner.blocks_info):
        return jsonify({'error': 'Block ID inválido'}), 404
    
    block = scanner.blocks_info[block_id - 1]
    return jsonify(block)

@app.route('/api/blocks/clear', methods=['POST'])
def clear_blocks():
    """Limpiar todos los bloques del proyecto"""
    global scanner, system_state
    
    if not scanner:
        return jsonify({'error': 'Sistema no inicializado'}), 500
    
    try:
        # Limpiar bloques y detecciones
        scanner.blocks_info = []
        scanner.detected_pools = []
        scanner.downloaded_tiles = []
        scanner.current_block = None
        
        # Limpiar estado del sistema
        system_state['scanning'] = False
        system_state['current_block'] = None
        system_state['scan_progress'] = {
            'current_tile': 0,
            'total_tiles': 0,
            'percentage': 0,
            'pools_found': 0,
            'message': 'Listo para escanear'
        }
        
        # Eliminar archivos del proyecto
        import os
        import glob
        project_name = scanner.project_name
        
        # Lista de archivos a eliminar (incluyendo variantes)
        files_to_delete = [
            f"{project_name}_blocks.json",
            f"{project_name}.json",
            f"{project_name}.csv",
            f"{project_name}.shp",
            f"{project_name}.shx",
            f"{project_name}.dbf",
            f"{project_name}.prj",
            f"{project_name}.cpg"
        ]
        
        # También buscar archivos de imágenes de bloques
        image_patterns = [
            f"{project_name}_bloque_*.png",
            f"{project_name}_complete_map.png",
            f"{project_name}_summary.png"
        ]
        
        deleted_files = []
        
        # Eliminar archivos específicos
        for file in files_to_delete:
            if os.path.exists(file):
                try:
                    os.remove(file)
                    deleted_files.append(file)
                except Exception as e:
                    print(f"⚠️ No se pudo eliminar {file}: {e}")
        
        # Eliminar archivos de imágenes
        for pattern in image_patterns:
            for file in glob.glob(pattern):
                try:
                    os.remove(file)
                    deleted_files.append(os.path.basename(file))
                except Exception as e:
                    print(f"⚠️ No se pudo eliminar {file}: {e}")
        
        # Guardar estado vacío
        scanner.save_blocks_info()
        
        # Guardar JSON vacío también
        empty_json = {
            'metadata': {
                'project_name': project_name,
                'total_detections': 0,
                'last_updated': datetime.now().isoformat(),
                'provider': 'google_satellite',
                'total_blocks': 0,
                'completed_blocks': 0,
                'area_coverage_km2': 0
            },
            'detections': []
        }
        json_file = f"{project_name}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(empty_json, f, indent=2, ensure_ascii=False)
        
        return jsonify({
            'success': True,
            'message': f'Bloques y detecciones limpiados completamente. {len(deleted_files)} archivo(s) eliminado(s).',
            'deleted_files': deleted_files
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Error al limpiar bloques: {str(e)}'}), 500

@app.route('/api/scan/start', methods=['POST'])
def start_scan():
    """Iniciar escaneo de un bloque"""
    global current_scan_thread, system_state
    
    if system_state['scanning']:
        return jsonify({'error': 'Ya hay un escaneo en curso'}), 400
    
    if not scanner:
        return jsonify({'error': 'Sistema no inicializado'}), 500
    
    data = request.json
    block_id = data.get('block_id')
    confidence = FIXED_CONFIDENCE
    
    if not block_id:
        return jsonify({'error': 'block_id requerido'}), 400
    
    if block_id < 1 or block_id > len(scanner.blocks_info):
        return jsonify({'error': 'Block ID inválido'}), 404
    
    system_state['scanning'] = True
    system_state['current_block'] = block_id
    
    current_scan_thread = threading.Thread(
        target=run_block_scan,
        args=(block_id, confidence),
        daemon=True
    )
    current_scan_thread.start()
    
    return jsonify({
        'success': True,
        'message': f'Escaneo del bloque {block_id} iniciado',
        'block_id': block_id
    })

def run_block_scan(block_id, confidence):
    """Ejecutar escaneo del bloque en background"""
    global system_state
    
    try:
        should_stop = lambda: not system_state['scanning']
        block = scanner.blocks_info[block_id - 1]
        
        system_state['scan_progress'] = {
            'current_tile': 0,
            'total_tiles': block['total_tiles'],
            'percentage': 0,
            'pools_found': 0,
            'message': f'Iniciando escaneo del bloque {block_id}...',
            'block_id': block_id
        }
        
        pools_found = scanner.scan_block(
            block_id=block_id,
            confidence_threshold=confidence,
            delay_range=(0.1, 0.3),
            stop_check=should_stop
        )

        if not system_state['scanning']:
            print(f"🛑 Escaneo del bloque {block_id} abortado por el usuario.")
            system_state['scan_progress']['message'] = 'Escaneo detenido.'
            return
        
        system_state['scan_progress']['message'] = f'¡Bloque {block_id} completado! {len(pools_found)} piscinas encontradas'
        system_state['scan_progress']['percentage'] = 100
        system_state['scan_progress']['pools_found'] = len(pools_found)
        
        print(f"Escaneo del bloque {block_id} completado: {len(pools_found)} piscinas")
        
    except Exception as e:
        print(f"Error en escaneo: {e}")
        system_state['scan_progress']['message'] = f'Error: {str(e)}'
    
    finally:
        system_state['scanning'] = False
        system_state['current_block'] = None

@app.route('/api/scan/progress')
def scan_progress():
    """Obtener progreso del escaneo actual"""
    return jsonify(system_state['scan_progress'])

@app.route('/api/scan/stop', methods=['POST'])
def stop_scan():
    """Detener escaneo"""
    global system_state
    
    system_state['scanning'] = False
    system_state['current_block'] = None
    
    return jsonify({
        'success': True,
        'message': 'Escaneo detenido'
    })

@app.route('/api/detections/all')
def get_all_detections():
    """Obtener todas las detecciones del proyecto"""
    if not scanner:
        return jsonify({'error': 'Sistema no inicializado'}), 500
    
    return jsonify({
        'total_detections': len(scanner.detected_pools),
        'detections': scanner.detected_pools,
        'project_name': scanner.project_name
    })

@app.route('/api/detections/by-block/<int:block_id>')
def get_detections_by_block(block_id):
    """Obtener detecciones de un bloque específico"""
    if not scanner:
        return jsonify({'error': 'Sistema no inicializado'}), 500
    
    block_detections = [
        d for d in scanner.detected_pools 
        if d.get('block_id') == block_id
    ]
    
    return jsonify({
        'block_id': block_id,
        'total': len(block_detections),
        'detections': block_detections
    })

@app.route('/api/export/csv')
def export_csv():
    """Exportar detecciones a CSV"""
    if not scanner or not scanner.detected_pools:
        return jsonify({'error': 'No hay datos para exportar'}), 404
    
    try:
        csv_file = scanner.save_results_csv(f"{scanner.project_name}.csv")
        return send_file(csv_file, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/export/json')
def export_json():
    """Exportar detecciones a JSON"""
    if not scanner or not scanner.detected_pools:
        return jsonify({'error': 'No hay datos para exportar'}), 404
    
    try:
        json_file = scanner.save_results_json(f"{scanner.project_name}.json")
        return send_file(json_file, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/export/shapefile')
def export_shapefile():
    """Exportar detecciones a Shapefile (ZIP)"""
    if not scanner or not scanner.detected_pools:
        return jsonify({'error': 'No hay datos para exportar'}), 404
    
    try:
        shp_base = f"{scanner.project_name}"
        scanner.save_results_shapefile(f"{shp_base}.shp")
        
        import zipfile
        zip_file = f"{shp_base}_shapefile.zip"
        
        with zipfile.ZipFile(zip_file, 'w') as zf:
            for ext in ['.shp', '.shx', '.dbf', '.prj', '.cpg']:
                file_path = f"{shp_base}{ext}"
                if os.path.exists(file_path):
                    zf.write(file_path, os.path.basename(file_path))
        
        return send_file(zip_file, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/project/summary')
def project_summary():
    """Resumen completo del proyecto"""
    if not scanner:
        return jsonify({'error': 'Sistema no inicializado'}), 500
    
    summary = scanner.get_scan_summary()
    
    if not summary:
        return jsonify({
            'message': 'No hay datos disponibles',
            'project_name': scanner.project_name
        })
    
    if scanner.detected_pools:
        confidences = [p['confidence'] for p in scanner.detected_pools]
        summary['confidence_stats'] = {
            'mean': float(sum(confidences) / len(confidences)),
            'max': float(max(confidences)),
            'min': float(min(confidences)),
            'high_confidence': len([c for c in confidences if c >= 0.8]),
            'medium_confidence': len([c for c in confidences if 0.6 <= c < 0.8]),
            'low_confidence': len([c for c in confidences if c < 0.6])
        }
    
    return jsonify(summary)

@app.route('/api/project/load', methods=['POST'])
def load_project():
    """Cargar proyecto existente"""
    global scanner, system_state
    
    data = request.json
    project_name = data.get('project_name')
    
    if not project_name:
        return jsonify({'error': 'project_name requerido'}), 400
    
    try:
        if not detector or detector == "DUMMY_DETECTOR":
            return jsonify({'error': 'Detector no cargado'}), 500
        
        scanner = PoolMapScanner(detector, project_name=project_name, progress_callback=update_scan_progress_state)
        system_state['project_name'] = project_name
        
        summary = scanner.get_scan_summary()
        
        return jsonify({
            'success': True,
            'message': f'Proyecto "{project_name}" cargado',
            'summary': summary
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/detections/spatial-join', methods=['POST'])
def spatial_join():
    """Cruzar todas las detecciones con las capas de barrios/catastro."""
    if not scanner or not geo_processor:
        return jsonify({'error': 'Sistema/GeoProcessor no inicializado'}), 500

    detections = scanner.detected_pools
    if not detections:
        return jsonify({'message': 'No hay detecciones para cruzar'}), 200

    try:
        updated_detections = geo_processor.spatial_join_detections(detections)
        scanner.detected_pools = updated_detections
        
        barrio_summary = geo_processor.calculate_barrio_summary(updated_detections)

        return jsonify({
            'success': True,
            'total_updated': len(updated_detections),
            'barrio_summary': barrio_summary,
            'message': 'Cruce espacial completado y lista de detecciones actualizada'
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Error en el cruce espacial: {str(e)}'}), 500

@app.route('/api/barrios/list')
def list_barrios():
    """Devuelve la lista de nombres de barrios."""
    global geo_processor
    if geo_processor and geo_processor.barrios_gdf is not None:
        barrios = geo_processor.get_barrios_list(column_name='NOMBRE')
        print(f"📋 Enviando lista de {len(barrios)} barrios al frontend")
        return jsonify({'barrios': barrios})
    
    print("⚠️ No hay barrios disponibles - GeoProcessor no inicializado o sin datos")
    return jsonify({'barrios': []})

@app.route('/api/visualize/map')
def visualize_map():
    """Generar mapa HTML de visualización"""
    if not scanner or not scanner.detected_pools:
        return jsonify({'error': 'No hay datos para visualizar'}), 404
    
    try:
        from core.pool_detection_utils import Visualizer
        
        temp_json = "temp_detections.json"
        scanner.save_results_json(temp_json)
        
        map_file = f"{scanner.project_name}_map.html"
        Visualizer.create_detection_map(temp_json, map_file)
        
        if os.path.exists(temp_json):
            os.remove(temp_json)
        
        return send_file(map_file, mimetype='text/html')
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- GESTIÓN DE HISTORIAL (NUEVO) ---

# Carpeta donde se guardarán los CSV históricos
HISTORY_DIR = os.path.join(config.BASE_DIR, 'data', 'history')
if not os.path.exists(HISTORY_DIR):
    os.makedirs(HISTORY_DIR)

@app.route('/api/history/list')
def list_history_files():
    """Lista los archivos CSV disponibles en la carpeta de historia"""
    files = glob.glob(os.path.join(HISTORY_DIR, "*.csv"))
    # Devuelve solo el nombre del archivo, ordenado por fecha de modificación (más nuevo primero)
    files.sort(key=os.path.getmtime, reverse=True)
    filenames = [os.path.basename(f) for f in files]
    return jsonify({'files': filenames})

@app.route('/api/history/upload', methods=['POST'])
def upload_history_file():
    """Sube un nuevo archivo CSV"""
    if 'file' not in request.files:
        return jsonify({'error': 'No se envió ningún archivo'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nombre de archivo vacío'}), 400
    
    if file and file.filename.endswith('.csv'):
        filename = secure_filename(file.filename)
        file.save(os.path.join(HISTORY_DIR, filename))
        return jsonify({'success': True, 'filename': filename})
    else:
        return jsonify({'error': 'El archivo debe ser un CSV'}), 400

@app.route('/api/history/delete/<filename>', methods=['DELETE'])
def delete_history_file(filename):
    """Borra un archivo histórico"""
    filename = secure_filename(filename)
    path = os.path.join(HISTORY_DIR, filename)
    
    if os.path.exists(path):
        try:
            os.remove(path)
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    else:
        return jsonify({'error': 'Archivo no encontrado'}), 404

@app.route('/api/history/get/<filename>')
def get_history_file(filename):
    """Sirve el contenido de un CSV específico"""
    filename = secure_filename(filename)
    path = os.path.join(HISTORY_DIR, filename)
    if os.path.exists(path):
        return send_file(path, mimetype='text/csv')
    else:
        return "Archivo no encontrado", 404
    
if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Pool Detection Web Interface')
    parser.add_argument('--model', default='resultados/modelo_piscinas.pth', 
                       help='Ruta al modelo entrenado')
    parser.add_argument('--project', default='pool_detection_project',
                       help='Nombre del proyecto')
    parser.add_argument('--port', type=int, default=5000,
                       help='Puerto del servidor')
    parser.add_argument('--host', default='0.0.0.0',
                       help='Host del servidor')
    
    args = parser.parse_args()
    
    print("="*60)
    print("🏊 POOL DETECTION SYSTEM - Web Interface")
    print("="*60)
    print(f"Inicializando sistema...")
    print(f"Modelo: {args.model}")
    print(f"Proyecto: {args.project}")
    
    if init_system(args.model, args.project):
        print(f"\n✅ Sistema listo!")
        print(f"🌐 Accede a: http://localhost:{args.port}")
        print("="*60)
        
        app.run(
            debug=False, 
            host=args.host, 
            port=args.port,
            threaded=True
        )
    else:
        print("\n❌ Error: No se pudo inicializar el sistema")
        print("Verifica que la ruta del modelo sea correcta")

@app.route('/api/barrios/geojson')
def get_barrios_geojson():
    """Devuelve la capa de barrios en formato GeoJSON para mostrar en el mapa."""
    global geo_processor
    
    if geo_processor and geo_processor.barrios_gdf is not None:
        try:
            geojson = geo_processor.get_barrios_geojson()
            return jsonify(geojson)
        except Exception as e:
            return jsonify({'error': f'Error generando GeoJSON: {str(e)}'}), 500
    
    # Retornar GeoJSON vacío si no hay datos
    return jsonify({
        'type': 'FeatureCollection',
        'features': []
    })

@app.route('/api/scan/start-all', methods=['POST'])
def start_scan_all():
    """Iniciar escaneo de TODOS los bloques pendientes"""
    global current_scan_thread, system_state
    
    if system_state['scanning']:
        return jsonify({'error': 'Ya hay un escaneo en curso'}), 400
    
    if not scanner or not scanner.blocks_info:
        return jsonify({'error': 'No hay bloques para escanear'}), 400
    
    data = request.json
    confidence = FIXED_CONFIDENCE
    
    # Verificar si hay pendientes
    pending = [b for b in scanner.blocks_info if b['status'] != 'completed']
    if not pending:
        return jsonify({'success': False, 'message': 'Todos los bloques ya están completados.'})

    system_state['scanning'] = True
    system_state['scan_progress']['pools_found'] = 0 # Reiniciar contador de sesión
    
    current_scan_thread = threading.Thread(
        target=run_batch_scan,
        args=(confidence,),
        daemon=True
    )
    current_scan_thread.start()
    
    return jsonify({
        'success': True,
        'message': f'Escaneo masivo iniciado. {len(pending)} bloques en cola.',
        'total_blocks': len(pending)
    })

@app.route('/api/catastro/geojson')
def get_catastro_geojson():
    """Devuelve la capa de catastro (parcelas) en formato GeoJSON."""
    global geo_processor
    
    if geo_processor and geo_processor.catastro_gdf is not None:
        try:
            geojson = geo_processor.get_catastro_geojson()
            return jsonify(geojson)
        except Exception as e:
            return jsonify({'error': f'Error generando GeoJSON: {str(e)}'}), 500
    
    return jsonify({
        'type': 'FeatureCollection',
        'features': []
    })

import urllib3 # Importante para silenciar la advertencia de seguridad que saldrá en la consola

# Desactivar advertencias de SSL no verificado (para que no llene la consola de spam)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

@app.route('/api/proxy/wms')
def proxy_wms():
    """
    Proxy WMS que salta la seguridad de Referer y de SSL.
    """
    target_url = "https://riocuarto.gov.ar/cgi-bin/mapserv"
    
    params = request.args.to_dict()
    
    # Asegurar parámetro 'map'
    if 'map' not in params:
        params['map'] = '/var/www/html/webriocuarto/V1/rioiv/htdocs/servicios_wms.map'
        
    fake_headers = {
        "Referer": "https://riocuarto.gov.ar/mapas/rioiv/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Host": "riocuarto.gov.ar"
    }
    
    try:
        # --- CAMBIO IMPORTANTE AQUÍ: verify=False ---
        resp = requests.get(target_url, params=params, headers=fake_headers, timeout=15, verify=False)
        
        excluded_headers = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
        headers = [(name, value) for (name, value) in resp.raw.headers.items()
                   if name.lower() not in excluded_headers]
        
        return Response(resp.content, resp.status_code, headers)
        
    except Exception as e:
        print(f"Error en proxy WMS: {e}")
        return jsonify({'error': str(e)}), 500
    
@app.route('/api/detections/export-csv-complete')
def export_complete_csv():
    """Exportar detecciones con TODAS las columnas catastrales."""
    if not scanner or not scanner.detected_pools:
        return jsonify({'error': 'No hay datos para exportar'}), 404
    
    try:
        import pandas as pd
        from datetime import datetime
        
        df = pd.DataFrame(scanner.detected_pools)
        
        desired_cols = [
            'lat', 'lon', 'confidence', 
            'barrio',   
            'NC2', 
            'P', 'M', 'S', 'C', 
            'IDP',      
            'ZVP',      
            'ZPU1',     
            'block_id', 'detection_timestamp'
        ]
        
        # Rellenar con 'N/A' las que falten
        for col in desired_cols:
            if col not in df.columns:
                df[col] = 'N/A'
        
        # Filtrar y ordenar
        df_export = df[desired_cols]
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_file = f"{scanner.project_name}_completo_{timestamp}.csv"
        
        # utf-8-sig es importante para que Excel lea bien las tildes y ñ
        df_export.to_csv(csv_file, index=False, encoding='utf-8-sig')
        
        return send_file(csv_file, as_attachment=True)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

def run_batch_scan(confidence):
    """
    Ejecutar escaneo de TODOS los bloques pendientes secuencialmente.
    """
    global scanner, system_state 
    
    try:
        should_stop = lambda: not system_state['scanning']
        
        if not scanner or not scanner.blocks_info:
             return

        pending_blocks = [b for b in scanner.blocks_info if b['status'] in ['pending', 'error']]
        total_blocks_to_scan = len(pending_blocks)
        
        # Inicializar estado explícito
        system_state['scan_progress']['finished'] = False 
        
        for index, block in enumerate(pending_blocks):
            if not system_state['scanning']:
                break
                
            block_id = block['block_id']
            system_state['current_block'] = block_id

            # 1. Resetear el porcentaje a 0 al iniciar cada bloque nuevo
            # para que la barra baje y vuelva a subir.
            system_state['scan_progress']['percentage'] = 0
            system_state['scan_progress']['finished'] = False
            
            progress_msg = f"Procesando Bloque {block_id} ({index + 1}/{total_blocks_to_scan})"
            system_state['scan_progress']['message'] = progress_msg
            system_state['scan_progress']['current_tile'] = 0
            system_state['scan_progress']['total_tiles'] = block['total_tiles']
            
            try:
                # Escanear bloque individual
                pools = scanner.scan_block(
                    block_id=block_id,
                    confidence_threshold=confidence,
                    delay_range=(0.05, 0.1), # Un poco más rápido
                    stop_check=should_stop 
                )
                
                # Acumular contador de piscinas encontradas en esta sesión
                system_state['scan_progress']['pools_found'] += len(pools)
                
            except Exception as e:
                print(f"❌ Error en bloque {block_id}: {e}")
                continue
        
        if system_state['scanning']:
            system_state['scan_progress']['message'] = "✅ ¡Escaneo de toda el área completado!"
            system_state['scan_progress']['percentage'] = 100
            system_state['scan_progress']['finished'] = True # SEÑAL FINAL
            
    except Exception as e:
        system_state['scan_progress']['message'] = f"Error crítico: {str(e)}"
        system_state['scan_progress']['finished'] = True
        
    finally:
        system_state['scanning'] = False
        system_state['current_block'] = None
