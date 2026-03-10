import json
import os


class Visualizer:
    @staticmethod
    def create_detection_map(detections_file_or_data, output_file="detection_map.html"):
        """Genera el mapa HTML de detecciones."""

        # 1. Cargar Datos
        detections = []
        try:
            if isinstance(detections_file_or_data, str) and os.path.exists(detections_file_or_data):
                with open(detections_file_or_data, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    detections = data.get('detections', [])
            elif isinstance(detections_file_or_data, dict):
                detections = detections_file_or_data.get('detections', [])
            elif isinstance(detections_file_or_data, list):
                detections = detections_file_or_data
        except Exception as e:
            print(f"Error cargando datos: {e}")

        detections_json = json.dumps(detections)

        # 2. Generar HTML
        html_content = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mapa de Detecciones</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.css" />
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" />
    <style>
        body, html {{ height: 100%; margin: 0; font-family: Arial, sans-serif; }}
        #map {{ height: 100%; width: 100%; }}
        .info-box {{ font-family: Arial; width: 220px; font-size: 13px; }}
        .info-box h4 {{ margin:0; color:#1e3a8a; border-bottom: 1px solid #ccc; padding-bottom: 5px; }}
        .thick-wms img {{
            filter: drop-shadow(1px 0 0 #06055E)
                    drop-shadow(-1px 0 0 #06055E)
                    drop-shadow(0 1px 0 #06055E)
                    drop-shadow(0 -1px 0 #06055E);
        }}
    </style>
</head>
<body>

<div id="map"></div>

<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/proj4js/2.9.0/proj4.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/proj4leaflet/1.0.2/proj4leaflet.min.js"></script>

<script>
    var detections = {detections_json};
    var map = L.map('map').setView([-33.124, -64.35], 14);

    map.createPane('contextPane'); map.getPane('contextPane').style.zIndex = 350;
    map.createPane('waterPane');   map.getPane('waterPane').style.zIndex = 360;
    map.createPane('poolPane');    map.getPane('poolPane').style.zIndex = 550;

    var googleSat = L.tileLayer('http://www.google.cn/maps/vt?lyrs=s@189&gl=cn&x={{x}}&y={{y}}&z={{z}}', {{
        maxZoom: 21, attribution: 'Google'
    }}).addTo(map);

    var osm = L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
        maxZoom: 19, attribution: 'OSM'
    }});

    var crsRioCuarto = new L.Proj.CRS('EPSG:22174',
        '+proj=tmerc +lat_0=-90 +lon_0=-63 +k=1 +x_0=4500000 +y_0=0 +ellps=WGS84 +towgs84=0,0,0,0,0,0,0 +units=m +no_defs',
        {{
            resolutions: [
                8192, 4096, 2048, 1024, 512, 256, 128,
                64, 32, 16, 8, 4, 2, 1, 0.5, 0.25, 0.125
            ]
        }}
    );

    var layerRedAgua = L.tileLayer.wms("/api/proxy/wms", {{
        layers: 'Red de agua', format: 'image/png', transparent: true,
        version: '1.1.1', uppercase: true, crs: crsRioCuarto,
        pane: 'waterPane', attribution: "Muni Río Cuarto",
        className: 'thick-wms', maxZoom: 22, minZoom: 0
    }});

    var layerBarrios = L.geoJSON(null, {{
        style: {{ color: "#ff7800", weight: 2, opacity: 0.8, fillOpacity: 0.05, dashArray: '5, 5' }},
        pane: 'contextPane',
        onEachFeature: function(f, l) {{ if(f.properties.NOMBRE) l.bindTooltip(f.properties.NOMBRE, {{direction:'center', permanent:false}}); }}
    }});
    fetch('/api/barrios/geojson').then(r=>r.json()).then(d=>layerBarrios.addData(d));

    var layerCatastro = L.geoJSON(null, {{
        style: {{ color: "#ffffff", weight: 0.5, opacity: 0.5, fillOpacity: 0 }},
        pane: 'contextPane',
        onEachFeature: function(f, l) {{ if(f.properties.nc2) l.bindPopup("NC: "+f.properties.nc2); }}
    }});
    fetch('/api/catastro/geojson').then(r=>r.json()).then(d=>layerCatastro.addData(d));

    var fgRects  = L.featureGroup({{ pane: 'poolPane' }}).addTo(map);
    var fgPoints = L.featureGroup({{ pane: 'poolPane' }});
    var fgConf   = L.featureGroup({{ pane: 'poolPane' }});

    detections.forEach(function(d) {{
        var lat = d.lat, lon = d.lon, conf = d.confidence;

        var popupHtml = `
            <div class="info-box">
                <h4>Pileta Detectada</h4>
                <hr style="margin:5px 0;">
                <b>ID Bloque:</b> ${{d.block_id || '-'}}<br>
                <b>Parcela:</b> ${{d.P || '-'}}<br>
                <b>Manzana:</b> ${{d.M || '-'}}<br>
                <b>Sección:</b> ${{d.S || '-'}}<br>
                <b>Circunscripción:</b> ${{d.C || '-'}}<br>
                <b>Nomenclatura:</b> ${{d.NC2 || '-'}}<br>
                <b>Barrio:</b> ${{d.barrio || '-'}}<br>
                <hr style="margin:5px 0;">
                <b>Área:</b> ${{d.area_m2 || '-'}} m²<br>
                <b>Confianza:</b> ${{(conf*100).toFixed(2)}}%<br>
                <small>Lat: ${{lat.toFixed(6)}}, Lon: ${{lon.toFixed(6)}}</small>
            </div>`;

        var bounds = null;
        if(d.bbox_geographic) {{
            var b = d.bbox_geographic;
            bounds = [[b.north, b.west], [b.south, b.east]];
        }}

        if(bounds) {{
            L.rectangle(bounds, {{ color: "#061ad6", weight: 3, fillColor: "#16C1C7", fillOpacity: 0.2 }}).bindPopup(popupHtml).addTo(fgRects);
        }} else {{
            L.circleMarker([lat, lon], {{ radius: 4, color: "#061ad6", fillColor: "#16C1C7" }}).bindPopup(popupHtml).addTo(fgRects);
        }}

        L.circleMarker([lat, lon], {{ radius: 4, color: "#00008B", fillColor: "#2CE7F5", fillOpacity: 1, weight: 2 }}).bindPopup(popupHtml).addTo(fgPoints);

        var colorConf = conf >= 0.85 ? '#00ff00' : (conf >= 0.6 ? '#ffa500' : '#ff0000');
        if(bounds) {{
            L.rectangle(bounds, {{ color: colorConf, weight: 2, fillOpacity: 0.3 }}).bindPopup(popupHtml).addTo(fgConf);
        }} else {{
            L.circleMarker([lat, lon], {{ radius: 4, color: colorConf }}).bindPopup(popupHtml).addTo(fgConf);
        }}
    }});

    if (detections.length > 0) {{
        var group = new L.featureGroup(detections.map(d => L.marker([d.lat, d.lon])));
        map.fitBounds(group.getBounds());
    }}

    var baseMaps = {{ "Google Satellite": googleSat, "Mapa Calles": osm }};
    var overlayMaps = {{
        "🟦 Recuadros (Piletas)": fgRects,
        "🔵 Puntos (Centro)": fgPoints,
        "🎨 Ver Confianza (Colores)": fgConf,
        "💧 Red de Agua (EMOS)": layerRedAgua,
        "🏘️ Barrios": layerBarrios,
        "📐 Catastro (Parcelas)": layerCatastro
    }};

    L.control.layers(baseMaps, overlayMaps, {{ collapsed: false }}).addTo(map);
</script>
</body>
</html>
"""
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"✅ Mapa generado: {output_file}")
            return output_file
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
