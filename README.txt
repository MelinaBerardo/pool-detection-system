# 🏊 Pool Detection System — Río Cuarto

Sistema de detección automática de piscinas mediante imágenes satelitales e Inteligencia Artificial, desarrollado para la ciudad de **Río Cuarto, Córdoba, Argentina**.

Utiliza un modelo **Mask R-CNN** entrenado sobre imágenes de Google Satellite para identificar piletas en parcelas urbanas, y cruza los resultados con datos catastrales oficiales (shapefile municipal) para generar reportes con nomenclatura, barrio, manzana y zonificación.

---

## 📸 Capturas

> _Dashboard de escaneo por bloques, visualizador histórico con capas WMS de red de agua, y exportación catastral en CSV._

---

## ✨ Funcionalidades

- **Escaneo por grilla** de toda la ciudad (100 bloques 10×10) o por barrio/manzana específica
- **Detección con IA** sobre tiles satelitales en zoom 19–20
- **Cruce catastral** con shapefiles municipales (nomenclatura, ZVP, ZPU1, ID parcela)
- **Visualizador histórico** para comparar detecciones entre períodos
- **Capa WMS** de red de agua de EMOS en tiempo real
- **Exportación a CSV** con todos los campos catastrales
- Interfaz web completa, corre localmente vía Docker

---

## 🗂️ Estructura del proyecto

```
pooldetected/
├── app.py                        # Servidor Flask (API + rutas)
├── config.py                     # Configuración centralizada
├── requirements.txt
├── docker-compose.yml
├── iniciar.bat                   # Arranque en Windows
├── iniciar.sh                    # Arranque en Linux/Mac
│
├── core/
│   ├── pool_detecttion_system.py # Modelo Mask R-CNN (PoolDetector)
│   ├── detection_map_bloques.py  # Scanner de tiles + lógica de bloques
│   ├── pool_detection_utils.py   # Generador de mapa HTML
│   └── geo_processor.py          # Procesamiento SIG (GeoProcessor)
│
├── templates/
│   ├── landing.html
│   ├── dashboard.html
│   ├── historica.html
│   └── mapa_visualizacion.html
│
├── data/                         # ⚠️ NO incluido en el repo (ver abajo)
│   ├── barrios.shp
│   ├── catastro.shp
│   └── manzanas.shp
│
└── resultados/                   # ⚠️ NO incluido en el repo (ver abajo)
    └── modelo_piscinas.pth
```

---

## 🚀 Instalación y uso

### Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado y corriendo

### Pasos

**Windows:**
```
Doble clic en iniciar.bat
```

**Linux / Mac:**
```bash
chmod +x iniciar.sh
./iniciar.sh
```

Cuando la consola muestre `Booting worker`, abrí el navegador en:
```
http://localhost:5000
```

> ⚠️ No cerrar la ventana de terminal mientras usás el sistema.

---

## 📦 Archivos necesarios (no incluidos en el repo)

Para que el sistema funcione completamente necesitás dos cosas que **no están en este repositorio**:

### 1. Modelo entrenado

Descargá el archivo `modelo_piscinas.pth` y colocalo en:
```
resultados/modelo_piscinas.pth
```

> 📥 **[Descargar modelo desde Google Drive](https://drive.google.com/file/d/17KN22Hx6T6lgjMuP7NOzv44X0BCiAJ3w/view?usp=sharing)** ← reemplazar con el link real

Sin el modelo, el sistema arranca en **modo prueba** (no detecta piscinas reales, pero podés explorar la interfaz y el visualizador histórico).

### 2. Shapefiles catastrales

Colocá los archivos `.shp` del municipio en la carpeta `data/`:
```
data/
├── barrios.shp   (+ .dbf, .shx, .prj)
├── catastro.shp  (+ .dbf, .shx, .prj)
└── manzanas.shp  (+ .dbf, .shx, .prj)
```

Sin estos archivos el sistema funciona, pero el cruce catastral no estará disponible y los barrios/manzanas no aparecerán en el mapa.

---

## 🛠️ Flujo de trabajo típico

```
1. Elegir modo: Grilla completa / Barrio / Manzana
2. Generar bloques en el mapa
3. Escanear bloque por bloque (o todos de una vez)
4. Clic en "Cruzar Catastro" para enriquecer con datos municipales
5. Descargar CSV con resultados completos
6. Subir el CSV al Visualizador Histórico para consulta futura
```

---

## ⚙️ Stack técnico

| Componente | Tecnología |
|---|---|
| Backend | Python · Flask · Gunicorn |
| Modelo IA | PyTorch · Mask R-CNN (ResNet-50 FPN) |
| Procesamiento SIG | GeoPandas · Shapely · PyProj |
| Imágenes satelitales | Google Maps Tile API (zoom 19) |
| Frontend | HTML · Leaflet.js · Proj4Leaflet |
| Capas WMS | Municipalidad de Río Cuarto (EMOS) |
| Deploy | Docker · Docker Compose |

---

## 📄 Licencia

Uso interno / académico. Para otros usos contactar a la autora.

---

**Autora:** Melina Berardo — melinaberardob@gmail.com
