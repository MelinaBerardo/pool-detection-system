SISTEMA DE DETECCIÓN DE PILETAS - RÍO CUARTO
============================================

-------------------
REQUISITOS PREVIOS:
-------------------

El entorno de ejecución está contenerizado para garantizar la compatibilidad.

1. INSTALACIÓN:
   Se requiere Docker Desktop (Win/Mac) o Docker Engine (Linux).
   Descarga oficial: https://www.docker.com/products/docker-desktop/

2. ESTADO DEL SERVICIO:
   Asegúrese de iniciar la aplicación Docker antes de ejecutar los scripts.
   El servicio debe reportar estado "Running" para poder levantar los contenedore.

--------------
CÓMO INICIAR:
--------------

Opción A: WINDOWS
-----------------
1. Haz doble clic en el archivo "iniciar.bat".
   (Si Windows muestra una pantalla azul de protección, haz clic en 
   "Más información" -> "Ejecutar de todas formas").

Opción B: LINUX / MAC
---------------------
Debido a seguridad, es necesario dar permisos la primera vez.
1. Abre una terminal en esta carpeta.
2. Copia y pega este comando para dar permisos:
   chmod +x iniciar.sh
3. Inicia el sistema ejecutando:
   ./iniciar.sh

-------
ACCESO:
-------
- Una vez veas "Sistema listo", entra a: http://localhost:5000

--------
DETENER:
--------
- Para detener el sistema, presiona Ctrl+C 

---------
CONTACTO: 
---------
melinaberardob@gmail.com