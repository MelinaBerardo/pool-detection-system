import geopandas as gpd
import pandas as pd
import os
import json
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

class GeoProcessor:
    def __init__(self, data_dir='data', barrios_shp='barrios.shp', catastro_shp='catastro.shp', manzanas_shp='manzanas.shp'):
        self.data_dir = data_dir
        self.barrios_path = os.path.abspath(os.path.join(data_dir, barrios_shp))
        self.catastro_path = os.path.abspath(os.path.join(data_dir, catastro_shp))
        self.manzanas_path = os.path.abspath(os.path.join(data_dir, manzanas_shp))
        
        self.barrios_gdf = None
        self.catastro_gdf = None
        self.manzanas_gdf = None
        
        self._load_layers()

    def _fix_crs_and_geometry(self, gdf, name):
        if not gdf.is_valid.all(): gdf['geometry'] = gdf.geometry.buffer(0)
        if gdf.crs is None:
            minx = gdf.total_bounds[0]
            if -180 <= minx <= 180: gdf.set_crs(epsg=4326, inplace=True)
            else: 
                try: gdf.set_crs(epsg=5346, inplace=True)
                except: gdf.set_crs(epsg=22174, inplace=True)
        if gdf.crs.to_epsg() != 4326:
            try: gdf = gdf.to_crs(epsg=4326)
            except: pass
        return gdf

    def _normalize_columns(self, gdf, layer_name):
        if gdf is None: return
        gdf.columns = [c.lower().strip() for c in gdf.columns]
        
        if layer_name == 'Catastro':
            mapping = {
                'NC2': ['nc2', 'nomenclatura'],
                'C': ['c', 'circ'],
                'S': ['s', 'sec'],
                'M': ['m', 'manz'],
                'P': ['p', 'parc'],
                'IDP': ['idp', 'id_parcela'],
                'ZVP': ['zvp'],
                'ZPU1': ['zpu1'],
                'BARRIO_CAT': ['vecinal', 'barrio']
            }
            renames = {}
            for target, options in mapping.items():
                if target in gdf.columns: continue
                for opt in options:
                    if opt in gdf.columns:
                        renames[opt] = target; break
            if renames: gdf.rename(columns=renames, inplace=True)

        if layer_name == 'Manzanas':
            col = 'id' if 'id' in gdf.columns else ('m' if 'm' in gdf.columns else 'manzana')
            if col:
                try: gdf[col] = pd.to_numeric(gdf[col], errors='coerce').fillna(0).astype(int).astype(str)
                except: gdf[col] = gdf[col].astype(str)
                gdf.rename(columns={col: 'MANZANA_ID'}, inplace=True)

        if layer_name == 'Barrios':
            for c in ['nombre', 'barrio', 'vecinal']:
                if c in gdf.columns: gdf.rename(columns={c: 'NOMBRE'}, inplace=True); break

    def _load_layers(self):
        if os.path.exists(self.barrios_path):
            try: 
                self.barrios_gdf = gpd.read_file(self.barrios_path)
                self.barrios_gdf = self._fix_crs_and_geometry(self.barrios_gdf, "Barrios")
                self._normalize_columns(self.barrios_gdf, "Barrios")
            except: pass
        if os.path.exists(self.manzanas_path):
            try:
                self.manzanas_gdf = gpd.read_file(self.manzanas_path)
                self.manzanas_gdf = self._fix_crs_and_geometry(self.manzanas_gdf, "Manzanas")
                self._normalize_columns(self.manzanas_gdf, "Manzanas")
            except: pass
        if os.path.exists(self.catastro_path):
            try:
                self.catastro_gdf = gpd.read_file(self.catastro_path)
                self.catastro_gdf = self._fix_crs_and_geometry(self.catastro_gdf, "Catastro")
                self._normalize_columns(self.catastro_gdf, "Catastro")
            except: pass

    # --- API ---
    def get_manzanas_list(self):
        if self.manzanas_gdf is not None and 'MANZANA_ID' in self.manzanas_gdf.columns:
            try: return sorted(self.manzanas_gdf['MANZANA_ID'].unique().tolist(), key=lambda x: int(x))
            except: return sorted(self.manzanas_gdf['MANZANA_ID'].unique().tolist())
        return []

    def get_manzanas_geojson(self):
        if self.manzanas_gdf is not None:
            return json.loads(self.manzanas_gdf[['MANZANA_ID', 'geometry']].to_json())
        return {"type": "FeatureCollection", "features": []}

    def get_barrios_list(self, column_name='NOMBRE'):
        if self.barrios_gdf is not None and 'NOMBRE' in self.barrios_gdf.columns:
            return sorted(self.barrios_gdf['NOMBRE'].dropna().astype(str).unique().tolist())
        return []
    
    def get_barrios_geojson(self):
        if self.barrios_gdf is not None:
            return json.loads(self.barrios_gdf[['NOMBRE', 'geometry']].to_json())
        return {"type": "FeatureCollection", "features": []}

    def _get_filtered_gdf(self, names, layer_type='barrio'):
        search_names = [str(n).upper() for n in names]
        if layer_type == 'barrio' and self.barrios_gdf is not None:
            gdf, col = self.barrios_gdf, 'NOMBRE'
        elif layer_type == 'manzana' and self.manzanas_gdf is not None:
            gdf, col = self.manzanas_gdf, 'MANZANA_ID'
        else: return None

        if col in gdf.columns:
            gdf['__temp'] = gdf[col].astype(str).str.upper()
            filtered = gdf[gdf['__temp'].isin(search_names)].copy()
            if filtered.crs.to_epsg() != 4326: filtered = filtered.to_crs(epsg=4326)
            return filtered
        return None

    def calculate_bounds_by_type(self, names, layer_type='barrio'):
        filtered = self._get_filtered_gdf(names, layer_type)
        if filtered is None or filtered.empty: raise ValueError("No data")
        b = filtered.total_bounds
        return {'lon_min': b[0], 'lat_min': b[1], 'lon_max': b[2], 'lat_max': b[3]}

    # --- CRUCE ---
    def spatial_join_detections(self, detections_list: list) -> list:
        if not detections_list: return []
        
        df = pd.DataFrame(detections_list)
        # Convertir a numérico seguro
        df['lat'] = pd.to_numeric(df['lat'], errors='coerce')
        df['lon'] = pd.to_numeric(df['lon'], errors='coerce')
        df = df.dropna(subset=['lat', 'lon'])
        
        gdf_points = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs="EPSG:4326")
        
        target_cols = ['NC2', 'C', 'S', 'M', 'P', 'IDP', 'ZVP', 'ZPU1', 'BARRIO_CAT']
        
        # 1. Join Catastro
        if self.catastro_gdf is not None:
            try:
                temp_catastro = self.catastro_gdf.to_crs(gdf_points.crs)
                cols_exist = [c for c in target_cols if c in temp_catastro.columns]
                joined = gpd.sjoin(gdf_points, temp_catastro[cols_exist + ['geometry']], how='left', predicate='within')
                joined = joined[~joined.index.duplicated(keep='first')]
                
                for col in target_cols:
                    key = 'barrio' if col == 'BARRIO_CAT' else col
                    if col in joined.columns: gdf_points[key] = joined[col].fillna('N/A').astype(str)
                    else: gdf_points[key] = 'N/A'
            except: pass
        
        # 2. Fallback Barrio
        if 'barrio' not in gdf_points.columns or (gdf_points['barrio'] == 'N/A').all():
            if self.barrios_gdf is not None:
                try:
                    joined_b = gpd.sjoin(gdf_points, self.barrios_gdf.to_crs(gdf_points.crs)[['NOMBRE', 'geometry']], how='left', predicate='within')
                    joined_b = joined_b[~joined_b.index.duplicated(keep='first')]
                    gdf_points['barrio'] = joined_b['NOMBRE'].fillna('Sin Asignar')
                except: pass
        
        # 3. ELIMINAR GEOMETRÍA ANTES DE DEVOLVER 
        if 'geometry' in gdf_points.columns:
            gdf_points = gdf_points.drop(columns=['geometry'])
            
        if 'index_right' in gdf_points.columns:
            gdf_points = gdf_points.drop(columns=['index_right'])

        return gdf_points.fillna('N/A').to_dict('records')

    def calculate_barrio_summary(self, detections_list):
        if not detections_list: return []
        try:
            df = pd.DataFrame(detections_list)
            if 'barrio' not in df.columns: return []
            return df.groupby('barrio').size().reset_index(name='total_piscinas').to_dict('records')
        except: return []

    def get_catastro_geojson(self):
        """Genera GeoJSON de la capa de parcelas/catastro."""
        if self.catastro_gdf is not None:
            try:

                cols = ['geometry']
                if 'nc2' in self.catastro_gdf.columns: cols.append('nc2')
                elif 'NC2' in self.catastro_gdf.columns: cols.append('NC2')
                
                return json.loads(self.catastro_gdf[cols].to_json())
            except Exception as e:
                print(f"Error generando Catastro GeoJSON: {e}")
                return {"type": "FeatureCollection", "features": []}
        return {"type": "FeatureCollection", "features": []}