# Python 3.12 Slim (más ligero, pero requiere instalar compiladores)
FROM python:3.12-slim

# Evita que Python genere archivos .pyc y mantiene los logs fluidos
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# -----------------------------------------------------------------------------
# 1. INSTALACIÓN DE DEPENDENCIAS DEL SISTEMA (CRÍTICO PARA GEOPANDAS Y OPENCV)
# -----------------------------------------------------------------------------
# - build-essential, gcc, g++: Para compilar librerías de Python
# - gdal-bin, libgdal-dev: Necesario para rasterio y geopandas
# - libgl1, libglib2.0-0: Necesario para OpenCV
# -----------------------------------------------------------------------------
RUN apt-get update && apt-get install -y \
    build-essential \
    gcc \
    g++ \
    gdal-bin \
    libgdal-dev \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------------------------------------------------------
# 2. CONFIGURACIÓN DE ENTORNO PARA GDAL
# -----------------------------------------------------------------------------
# Esto ayuda a que pip encuentre los archivos de cabecera de GDAL al compilar
ENV CPLUS_INCLUDE_PATH=/usr/include/gdal
ENV C_INCLUDE_PATH=/usr/include/gdal

# Copiar los requerimientos para aprovechar la caché de Docker
COPY requirements.txt .

# -----------------------------------------------------------------------------
# 3. INSTALACIÓN DE LIBRERÍAS PYTHON
# -----------------------------------------------------------------------------
RUN pip install --upgrade pip
RUN pip install --no-cache-dir numpy==1.26.4
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el resto del código
COPY . .

# Crear carpetas necesarias para que la app no falle al intentar guardar
RUN mkdir -p resultados data static core templates

# -----------------------------------------------------------------------------
# 4. PUERTO Y EJECUCIÓN
# -----------------------------------------------------------------------------
# Puerto 5000
EXPOSE 5000

# Gunicorn con timeout infinito porque el procesamiento de imágenes es lento
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--timeout", "0", "app:app"]
