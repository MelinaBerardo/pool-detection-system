=======================================================
📘 Manual de Usuario: Sistema de Detección de Piscinas
=======================================================

Este documento detalla cómo utilizar la interfaz web del sistema de detección de piscinas mediante imágenes satelitales e Inteligencia Artificial.
----------------------
🚀 Inicio del Sistema
----------------------
Al abrir la aplicación en tu navegador (usualmente http://localhost:5000), verás la Pantalla de Bienvenida. Aquí tienes dos opciones principales:

   ☑️​ Visualizar Datos Históricos: Para consultar detecciones guardadas previamente, comparar años o gestionar archivos CSV.

   ☑️​ Realizar Nuevas Detecciones: Para acceder al panel de control (Dashboard) y procesar nuevas imágenes en tiempo real.

--------------------------------
🛠️ Panel de Control (Dashboard)
--------------------------------
Esta es la herramienta principal para detectar piscinas. El flujo de trabajo se divide en 3 pasos:

1. Selección de Modo de Escaneo (Panel Izquierdo)

El sistema permite definir el área de búsqueda de tres formas:

    📍 Grilla (Río Cuarto): Genera automáticamente una cuadrícula de 10x10 bloques que cubre toda la ciudad. Ideal para barridos generales.

    🏘️ Barrio: Te permite seleccionar uno o varios barrios específicos de una lista (se puede selecionar desde el mapa). 
               El sistema buscará solo dentro de los límites oficiales de esos barrios.

    🍎 Manzana: Permite seleccionar manzanas catastrales específicas por su ID. Útil para búsquedas especificas.

  ⚠️ ​IMPORTANTE --> Botón "Generar/Preparar": Una vez seleccionado el modo, haz clic en este botón para dibujar los bloques en el mapa.

2. Ejecución del Escaneo (Panel Derecho)

Una vez generados los bloques en el mapa:

    Selección: Haz clic sobre un recuadro (bloque) en el mapa para seleccionarlo. Se pondrá de color azul.

    🔍 Escanear Bloque Seleccionado: Inicia la inteligencia artificial solo en ese recuadro.

    🚀 Escanear TODOS: Inicia una cola de trabajo para procesar todos los bloques pendientes uno por uno automáticamente.

    Barra de Progreso: Verás el avance del procesamiento en tiempo real.

    Nota: Los bloques cambian de color según su estado:

        🟡 Amarillo: Pendiente.

        🔵 Azul: Escaneando.

        🟢 Verde: Completado (Piscinas encontradas).

        🔴 Rojo: Error.

3. Procesamiento y Exportación (Pie de Página)

⚠️ ​IMPORTANTE --> Cuando el escaneo termina, tienes herramientas avanzadas (si no lo aplicas, no se carga): 

    🔗 Cruzar Catastro: Esta es una función crítica. Cruza las coordenadas de las piletas detectadas con los archivos Shapefile (.shp) cargados en el sistema.

        Resultado: Agrega información de Nomenclatura, Barrio, Manzana, Lote, Zonificación (ZVP/ZPU1) a cada detección.

    💾 Descargar CSV: Genera un archivo Excel/CSV con todas las detecciones enriquecidas con los datos catastrales.

--------------------------
🗺️ Visualizador Histórico
--------------------------
Este módulo permite gestionar la base de datos de detecciones a lo largo del tiempo.
Funcionalidades Clave:

    Selector de Archivos: En la barra superior, verás un menú desplegable. Aquí puedes cambiar entre diferentes archivos cargados (ej: detecciones_2024.csv, detecciones_2025.csv).

    📂 Subir Nuevo: Si generaste un nuevo CSV en el Dashboard, puedes cargarlo aquí para visualizarlo. El sistema detectará automáticamente las columnas nuevas (Nomenclatura, Fecha, Zonificación).

    🗑️ Borrar: Elimina archivos obsoletos o pruebas fallidas del historial.

---------
🗺️ Mapa:
---------

Al hacer clic en un punto (pileta), verás una ficha detallada con:

    Barrio y Nomenclatura Catastral.

    ID de Parcela.

    Grilla Catastral: Circunscripción, Sección, Manzana, Parcela.

    Datos IA: Nivel de confianza (%) y Fecha de detección.

🌍 Herramientas del Mapa

En ambas pantallas (Dashboard e Histórico), cuentas con un control de capas (icono de capas en la esquina superior derecha del mapa):

    Capas Base:

        Google Satellite: Imágenes satelitales de alta resolución.

        Mapa Calles (OSM): Vista vectorial para ubicar nombres de calles.

    Capas de Información (Overlays):

        💧 Red de Agua (EMOS): Conexión directa (WMS) con la Municipalidad para ver cañerías de agua.

        📐 Catastro: Muestra las divisiones de parcelas (lotes).

        🏘️ Barrios: Muestra los límites barriales oficiales.

        🔍 Detecciones: Muestra los puntos/recuadros de las piscinas.

---------------------------------
❓​❓​ Preguntas Frecuentes y Tips
---------------------------------

    ¿Qué significan los colores de los puntos?

        🟢 Verde: Confianza Alta (>85%). Muy probable que sea una piscina.

        🟠 Naranja: Confianza Media.

        🔴 Rojo: Confianza Baja. Requiere verificación visual.

    El sistema se detuvo en "Escanear Todos":

        Puede deberse a una micro-interrupción de internet. Puedes volver a darle clic a "Escanear TODOS" y el sistema retomará desde donde dejó (no escaneará lo que ya está en verde).

    No veo la Nomenclatura en el CSV:

        Asegúrate de haber presionado el botón "🔗 Cruzar Catastro" antes de descargar el archivo. Si no lo haces, solo tendrás coordenadas GPS sin datos municipales.