"""
Archivo de configuración para Pool Detection System
"""
import os

# ==================== RUTAS ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
CORE_DIR = os.path.join(BASE_DIR, 'core')
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')
STATIC_DIR = os.path.join(BASE_DIR, 'static')
RESULTS_DIR = os.path.join(BASE_DIR, 'resultados')

# ==================== MODELO ====================
MODEL_PATH = os.path.join(RESULTS_DIR, 'modelo_piscinas.pth')
MODEL_TYPE = 'maskrcnn_resnet50_fpn'

# ==================== PROYECTO ====================
DEFAULT_PROJECT_NAME = 'pool_detection_project'
PROJECTS_DATA_DIR = BASE_DIR

# ==================== DETECCIÓN ====================
# Configuración de detección
DETECTION_CONFIG = {
    'confidence_threshold': 0.4,
    'min_confidence': 0.3,
    'max_confidence': 1,
    'default_zoom': 20,
    'min_zoom': 17,
    'max_zoom': 20
}

# ==================== ESCANEO ====================
# Configuración de escaneo
SCAN_CONFIG = {
    'default_blocks_x': 10,
    'default_blocks_y': 10,
    'max_blocks_x': 20,
    'max_blocks_y': 20,
    'default_radius_km': 1.0,
    'min_radius_km': 0.1,
    'max_radius_km': 10.0,
    'delay_between_tiles': (0.1, 0.3),  # (min, max) segundos
    'gc_frequency': 50  # Garbage collection cada X tiles
}

# ==================== MAPAS ====================
# Proveedores de tiles
TILE_PROVIDERS = {
    'google_satellite': {
        'url': 'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
        'attribution': 'Google Satellite',
        'max_zoom': 20
    },
    'esri_satellite': {
        'url': 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        'attribution': 'Esri World Imagery',
        'max_zoom': 20
    },
    'openstreetmap': {
        'url': 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
        'attribution': 'OpenStreetMap',
        'max_zoom': 20
    }
}

DEFAULT_PROVIDER = 'google_satellite'

# ==================== SERVIDOR WEB ====================
# Configuración Flask
FLASK_CONFIG = {
    'host': '0.0.0.0',
    'port': 5000,
    'debug': False,
    'threaded': True
}

# CORS
CORS_ENABLED = True

# ==================== EXPORTACIÓN ====================
# Formatos de exportación
EXPORT_FORMATS = {
    'csv': True,
    'json': True,
    'shapefile': True,
    'geojson': True,
    'kml': False  # Deshabilitado por ahora
}

# Configuración de imágenes
IMAGE_CONFIG = {
    'create_block_images': True,
    'create_summary_images': True,
    'image_format': 'PNG',
    'image_quality': 95,
    'box_color': (0, 255, 0),  # Verde en BGR
    'box_thickness': 2,
    'show_confidence': True,
    'confidence_min_display': 0.6
}

# ==================== SISTEMA ====================
# Configuración del sistema
SYSTEM_CONFIG = {
    'auto_save': True,
    'save_frequency': 10,  # Guardar cada X bloques escaneados
    'backup_enabled': True,
    'max_retries': 3,
    'timeout_seconds': 10
}

# ==================== COORDENADAS POR DEFECTO ====================
# Área de ejemplo: Río Cuarto, Córdoba, Argentina
DEFAULT_LOCATION = {
    'center_lat': -33.12139877747587,
    'center_lon': -64.39519839669897,
    'radius_km': 1.0,
    'name': 'Río Cuarto, Córdoba'
}

# Otras ubicaciones predefinidas
PREDEFINED_LOCATIONS = {
    'rio_cuarto': {
        'center_lat': -33.12139877747587,
        'center_lon': -64.39519839669897,
        'radius_km': 1.0,
        'name': 'Río Cuarto'
    },
    'cordoba_capital': {
        'center_lat': -31.4201,
        'center_lon': -64.1888,
        'radius_km': 2.0,
        'name': 'Córdoba Capital'
    },
    'buenos_aires': {
        'center_lat': -34.6037,
        'center_lon': -58.3816,
        'radius_km': 3.0,
        'name': 'Buenos Aires'
    }
}

# ==================== LOGGING ====================
# Configuración de logs
LOGGING_CONFIG = {
    'enabled': True,
    'level': 'INFO',  # DEBUG, INFO, WARNING, ERROR
    'log_file': os.path.join(BASE_DIR, 'pool_detection.log'),
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
}

# ==================== VALIDACIÓN ====================
def validate_config():
    """Validar configuración al iniciar"""
    errors = []
    
    # Verificar directorio de resultados
    if not os.path.exists(RESULTS_DIR):
        errors.append(f"Directorio de resultados no existe: {RESULTS_DIR}")
    
    # Verificar modelo
    if not os.path.exists(MODEL_PATH):
        errors.append(f"Modelo no encontrado: {MODEL_PATH}")
    
    # Verificar templates
    if not os.path.exists(TEMPLATES_DIR):
        errors.append(f"Directorio de templates no existe: {TEMPLATES_DIR}")
    
    return errors

def create_directories():
    """Crear directorios necesarios si no existen"""
    directories = [RESULTS_DIR, STATIC_DIR, CORE_DIR]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
    
    # Crear subdirectorios de static
    os.makedirs(os.path.join(STATIC_DIR, 'css'), exist_ok=True)
    os.makedirs(os.path.join(STATIC_DIR, 'js'), exist_ok=True)
    
    print(f"✅ Directorios creados/verificados")

# ==================== UTILIDADES ====================
def get_tile_provider_url(provider_name=None):
    """Obtener URL del proveedor de tiles"""
    if provider_name is None:
        provider_name = DEFAULT_PROVIDER
    
    return TILE_PROVIDERS.get(provider_name, TILE_PROVIDERS[DEFAULT_PROVIDER])['url']

def calculate_bounds_from_center(center_lat, center_lon, radius_km):
    """
    Calcular coordenadas límite desde centro y radio
    
    Args:
        center_lat: Latitud central
        center_lon: Longitud central
        radius_km: Radio en kilómetros
    
    Returns:
        dict: {'lat_min', 'lat_max', 'lon_min', 'lon_max'}
    """
    import math
    
    # Convertir radio a grados aproximadamente
    # 1 grado de latitud ≈ 111.32 km
    lat_delta = radius_km / 111.32
    
    # 1 grado de longitud varía con la latitud
    lon_delta = radius_km / (111.32 * math.cos(math.radians(center_lat)))
    
    return {
        'lat_min': center_lat - lat_delta,
        'lat_max': center_lat + lat_delta,
        'lon_min': center_lon - lon_delta,
        'lon_max': center_lon + lon_delta
    }

def get_project_files(project_name):
    """Obtener rutas de archivos del proyecto"""
    return {
        'blocks': os.path.join(PROJECTS_DATA_DIR, f"{project_name}_blocks.json"),
        'detections': os.path.join(PROJECTS_DATA_DIR, f"{project_name}.json"),
        'csv': os.path.join(PROJECTS_DATA_DIR, f"{project_name}.csv"),
        'shapefile': os.path.join(PROJECTS_DATA_DIR, f"{project_name}.shp")
    }

# ==================== INFORMACIÓN DEL SISTEMA ====================
def print_config_info():
    """Mostrar información de configuración"""
    print("\n" + "="*60)
    print("🏊 POOL DETECTION SYSTEM - Configuración")
    print("="*60)
    print(f"📁 Directorio base: {BASE_DIR}")
    print(f"🤖 Modelo: {MODEL_PATH}")
    print(f"📦 Proyecto por defecto: {DEFAULT_PROJECT_NAME}")
    print(f"🗺️  Proveedor de mapas: {DEFAULT_PROVIDER}")
    print(f"📍 Ubicación por defecto: {DEFAULT_LOCATION['name']}")
    print(f"   Lat: {DEFAULT_LOCATION['center_lat']:.6f}")
    print(f"   Lon: {DEFAULT_LOCATION['center_lon']:.6f}")
    print(f"   Radio: {DEFAULT_LOCATION['radius_km']} km")
    print(f"🌐 Servidor: {FLASK_CONFIG['host']}:{FLASK_CONFIG['port']}")
    print("="*60 + "\n")

if __name__ == "__main__":
    # Crear directorios necesarios
    create_directories()
    
    # Mostrar información
    print_config_info()
    
    # Validar configuración
    errors = validate_config()
    if errors:
        print("⚠️  ADVERTENCIAS:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("✅ Configuración válida")
    
    # Probar cálculo de bounds
    print("\n📐 Ejemplo de cálculo de área:")
    bounds = calculate_bounds_from_center(
        DEFAULT_LOCATION['center_lat'],
        DEFAULT_LOCATION['center_lon'],
        DEFAULT_LOCATION['radius_km']
    )
    print(f"Centro: ({DEFAULT_LOCATION['center_lat']:.6f}, {DEFAULT_LOCATION['center_lon']:.6f})")
    print(f"Radio: {DEFAULT_LOCATION['radius_km']} km")
    print(f"Bounds calculados:")
    print(f"  Lat: {bounds['lat_min']:.6f} a {bounds['lat_max']:.6f}")
    print(f"  Lon: {bounds['lon_min']:.6f} a {bounds['lon_max']:.6f}")