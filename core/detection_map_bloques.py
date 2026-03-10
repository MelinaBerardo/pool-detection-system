import math
import requests
import time
import random
import os
import json
from datetime import datetime
import cv2
import numpy as np
from PIL import Image
import io
from shapely.geometry import Point, shape
import pandas as pd


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (np.int_, np.intc, np.intp, np.int8,
                            np.int16, np.int32, np.int64, np.uint8,
                            np.uint16, np.uint32, np.uint64)):
            return int(obj)
        elif isinstance(obj, (np.float_, np.float16, np.float32, np.float64)):
            return float(obj)
        elif isinstance(obj, (np.ndarray,)):
            return obj.tolist()
        return json.JSONEncoder.default(self, obj)

class PoolMapScanner:
    def __init__(self, pool_detector, project_name="pool_detection_project", progress_callback=None):
        self.pool_detector = pool_detector
        self.project_name = project_name
        self.progress_callback = progress_callback
        
        
        self.provider_config = {
            'url': 'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
            'max_zoom': 19,
            'attribution': 'Google Satellite'
        }
        '''
        self.provider_config = {
            'url': 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            'attribution': 'Tiles © Esri — Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
        }
        '''
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        self.detected_pools = []
        self.blocks_info = []
        self.current_block = None
        self.load_existing_data()

    # --- UTILIDADES GEOGRÁFICAS ---
    def deg2num(self, lat_deg, lon_deg, zoom):
        lat_rad = math.radians(lat_deg)
        n = 2.0 ** zoom
        x = int((lon_deg + 180.0) / 360.0 * n)
        y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
        return (x, y)

    def num2deg(self, x, y, zoom):
        n = 2.0 ** zoom
        lon_deg = x / n * 360.0 - 180.0
        lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * y / n)))
        lat_deg = math.degrees(lat_rad)
        return (lat_deg, lon_deg)

    def meters_per_pixel(self, lat, zoom):
        return 156543.03392 * math.cos(math.radians(lat)) / (2 ** zoom)

    def create_blocks(self, lat_min, lat_max, lon_min, lon_max, blocks_x=3, blocks_y=3, zoom=19, save_blocks_info=True):
        blocks = []
        block_id = 1
        lat_step = (lat_max - lat_min) / blocks_y
        lon_step = (lon_max - lon_min) / blocks_x
        
        for row in range(blocks_y):
            for col in range(blocks_x):
                b_lat_min = lat_min + (row * lat_step)
                b_lat_max = lat_min + ((row + 1) * lat_step)
                b_lon_min = lon_min + (col * lon_step)
                b_lon_max = lon_min + ((col + 1) * lon_step)
                
                center_lat = (b_lat_min + b_lat_max) / 2
                area = (abs(b_lat_max - b_lat_min) * 111.32) * (abs(b_lon_max - b_lon_min) * 111.32 * math.cos(math.radians(center_lat)))
                
                min_x, max_y = self.deg2num(b_lat_max, b_lon_min, zoom)
                max_x, min_y = self.deg2num(b_lat_min, b_lon_max, zoom)
                total_tiles = (abs(max_x - min_x) + 1) * (abs(max_y - min_y) + 1)

                blocks.append({
                    'block_id': block_id, 'row': row, 'col': col,
                    'lat_min': b_lat_min, 'lat_max': b_lat_max,
                    'lon_min': b_lon_min, 'lon_max': b_lon_max,
                    'center_lat': center_lat, 'center_lon': (b_lon_min + b_lon_max) / 2,
                    'total_tiles': total_tiles,
                    'estimated_time_minutes': (total_tiles * 0.3) / 60,
                    'area_km2': area,
                    'status': 'pending', 'created_timestamp': datetime.now().isoformat(),
                    'pools_found': 0
                })
                block_id += 1
        
        self.blocks_info = blocks
        if save_blocks_info: self.save_blocks_info()
        return blocks

    def download_and_analyze_tile(self, x, y, z, confidence_threshold=0.5):
        url = self.provider_config['url'].format(x=x, y=y, z=z)
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code != 200: return []
            
            image = Image.open(io.BytesIO(response.content))
            image_array = np.array(image.convert('RGB'))
            
            if self.pool_detector == "DUMMY_DETECTOR":
                boxes, scores = np.array([]), np.array([])
            else:
                try:
                    boxes, scores, masks = self.pool_detector.detect_pools(image_array, confidence_threshold=confidence_threshold)
                except: return []

            lat_top, lon_left = self.num2deg(x, y, z)
            lat_bottom, lon_right = self.num2deg(x + 1, y + 1, z)
            tile_h, tile_w = image_array.shape[:2]
            
            pool_coordinates = []
            
            for box, score in zip(boxes, scores):
                x1, y1, x2, y2 = box
                if (x2 - x1) < 10 or (y2 - y1) < 10: continue

                pool_lon_west = lon_left + (lon_right - lon_left) * (x1 / tile_w)
                pool_lon_east = lon_left + (lon_right - lon_left) * (x2 / tile_w)
                pool_lat_north = lat_top + (lat_bottom - lat_top) * (y1 / tile_h)
                pool_lat_south = lat_top + (lat_bottom - lat_top) * (y2 / tile_h)
                
                center_lat = (pool_lat_north + pool_lat_south) / 2
                center_lon = (pool_lon_west + pool_lon_east) / 2
                
                mpp = self.meters_per_pixel(center_lat, z)
                width_m = float((x2 - x1) * mpp * 0.6)
                height_m = float((y2 - y1) * mpp * 0.6)
                area_m2 = float(width_m * height_m)

                pool_data = {
                    'lat': float(center_lat),
                    'lon': float(center_lon),
                    'confidence': float(score),
                    'tile_x': int(x), 'tile_y': int(y), 'tile_zoom': int(z),
                    'bbox_pixel': [int(c) for c in box],
                    'bbox_geographic': {
                        'north': float(pool_lat_north),
                        'south': float(pool_lat_south),
                        'east': float(pool_lon_east),
                        'west': float(pool_lon_west)
                    },
                    'area_m2': float(round(area_m2, 2)),
                    'detection_timestamp': datetime.now().isoformat(),
                    'block_id': self.current_block['block_id'] if self.current_block else None
                }
                pool_coordinates.append(pool_data)
            
            return pool_coordinates
        except: return []

    def scan_area(self, lat_min, lat_max, lon_min, lon_max, zoom=19, 
                  confidence_threshold=0.3, delay_range=(0.1, 0.5), 
                  filtering_polygon=None, stop_check=None): 
        
        x1, y1 = self.deg2num(lat_max, lon_min, zoom)
        x2, y2 = self.deg2num(lat_min, lon_max, zoom)
        
        x_min, x_max = min(x1, x2), max(x1, x2)
        y_min, y_max = min(y1, y2), max(y1, y2)
        
        total_tiles = (abs(x_max - x_min) + 1) * (abs(y_max - y_min) + 1)
        all_pools = []
        processed_tiles = 0
        
        # --- POLÍGONO ESTRICTO ---
        safe_polygon = filtering_polygon

        print(f"  Iniciando escaneo: Zoom {zoom}, Tiles: {total_tiles}")

        for x in range(x_min, x_max + 1):
            for y in range(y_min, y_max + 1):
                
                # --- CHEQUEO DE PARADA INMEDIATA ---
                if stop_check is not None and stop_check():
                    print("🛑 Detención inmediata ejecutada en scan_area")
                    # Guardamos lo que tengamos hasta ahora antes de salir
                    self.detected_pools.extend(all_pools) 
                    return all_pools
                # --------------------------------------

                processed_tiles += 1
                pools = self.download_and_analyze_tile(x, y, zoom, confidence_threshold)

                
                valid_pools = []
                for p in pools:


                    # Filtro Duplicados
                    is_dup = False
                    for existing in self.detected_pools:
                        dist = math.sqrt((p['lat']-existing['lat'])**2 + (p['lon']-existing['lon'])**2)
                        if dist < 0.00005: is_dup = True; break
                    if is_dup: continue

                    # Filtro Polígono ESTRICTO
                    if safe_polygon:
                        if safe_polygon.contains(Point(p['lon'], p['lat'])):
                            valid_pools.append(p)
                    else:
                        valid_pools.append(p)
                
                all_pools.extend(valid_pools)
                
                if self.progress_callback:
                    pct = (processed_tiles / total_tiles) * 100
                    msg = f"Escaneando... {processed_tiles}/{total_tiles}. Encontradas: {len(all_pools)}"
                    self.progress_callback(processed_tiles, total_tiles, pct, len(all_pools), msg)
                
                time.sleep(random.uniform(*delay_range))
        
        self.detected_pools.extend(all_pools)
        return all_pools
    
    # --- MÉTODOS DE SOPORTE ---
    def load_existing_data(self):
        f = f"{self.project_name}.json"
        if os.path.exists(f):
            try: 
                with open(f,'r') as file: self.detected_pools = json.load(file).get('detections', [])
            except: pass
        
        fb = f"{self.project_name}_blocks.json"
        if os.path.exists(fb):
            try: 
                with open(fb,'r') as file: self.blocks_info = json.load(file).get('blocks', [])
            except: pass

    def save_blocks_info(self):
        try:
            with open(f"{self.project_name}_blocks.json", 'w') as f:
                json.dump({'blocks': self.blocks_info}, f, indent=2, cls=NumpyEncoder)
        except: pass

    def save_accumulated_results(self):
        try:
            data = {
                'metadata': {'updated': datetime.now().isoformat()},
                'detections': self.detected_pools
            }
            with open(f"{self.project_name}.json", 'w') as f: json.dump(data, f, indent=2, cls=NumpyEncoder)
        except Exception as e:
            print(f"CRÍTICO: Error guardando resultados JSON: {e}")
        return {'json': f"{self.project_name}.json"}
    
    def save_results_csv(self, filename):
        try:
            df = pd.DataFrame(self.detected_pools)
            df.to_csv(filename, index=False)
        except: pass
        return filename
    
    def save_results_json(self, filename):
        try:
            with open(filename, 'w') as f: json.dump({'detections': self.detected_pools}, f, cls=NumpyEncoder)
        except: pass
        return filename
        
    def save_results_shapefile(self, filename): return filename

    def get_scan_summary(self):
        """Genera el resumen para el frontend"""
        if not self.blocks_info:
            return None
        
        completed = [b for b in self.blocks_info if b['status'] == 'completed']
        pending = [b for b in self.blocks_info if b['status'] == 'pending']
        error = [b for b in self.blocks_info if b['status'] == 'error']
        
        total_pools = len(self.detected_pools)
        completed_area = sum(b.get('area_km2', 0) for b in completed)
        total_area = sum(b.get('area_km2', 0) for b in self.blocks_info)
        
        # Evitar división por cero
        progress = (len(completed) / len(self.blocks_info)) * 100 if self.blocks_info else 0
        
        return {
            'total_blocks': len(self.blocks_info),
            'completed_blocks': len(completed),
            'pending_blocks': len(pending),
            'error_blocks': len(error),
            'total_pools_found': total_pools,
            'completed_area_km2': completed_area,
            'total_area_km2': total_area,
            'progress_percentage': progress
        }

    def scan_block(self, block_id, confidence_threshold=0.3, delay_range=(0.1, 0.5), stop_check=None):
        if block_id < 1 or block_id > len(self.blocks_info): return []
        block = self.blocks_info[block_id-1]
        self.current_block = block
        
        poly = shape(block['geometry']) if 'geometry' in block else None
        
        current_zoom = 19

        block['status'] = 'scanning'
        self.save_blocks_info()
        
        try:
            pools = self.scan_area(
                block['lat_min'], block['lat_max'], block['lon_min'], block['lon_max'],
                zoom=current_zoom,
                confidence_threshold=confidence_threshold,
                delay_range=delay_range,
                filtering_polygon=poly,
                stop_check=stop_check
            )
            block['status'] = 'completed'
            block['pools_found'] = len(pools)
            
            if stop_check and stop_check():
             block['status'] = 'pending' 
             print(f"⚠️ Bloque {block_id} interrumpido.")
            else:
             block['status'] = 'completed'
             
            block['pools_found'] = len(pools)

            self.save_accumulated_results()
            self.save_blocks_info()
            return pools
            
        except Exception as e:
            print(f"Error bloque {block_id}: {e}")
            block['status'] = 'error'
            return []

# FUNCIÓN EXTERNA
def calculate_bounding_box(lat: float, lon: float, radius_km: float) -> dict:
    lat_delta = radius_km / 111.32
    lon_delta = radius_km / (111.32 * math.cos(math.radians(lat))) if math.cos(math.radians(lat)) != 0 else 0.001
    return {
        'lat_min': lat - lat_delta,
        'lat_max': lat + lat_delta,
        'lon_min': lon - lon_delta,
        'lon_max': lon + lon_delta
    }