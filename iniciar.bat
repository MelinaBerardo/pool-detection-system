@echo off
cls
echo =======================================================
echo    SISTEMA DE DETECCION DE PILETAS - POOL DETECTED
echo =======================================================
echo.
echo [1/2] Verificando sistema...
echo.
echo -------------------------------------------------------
echo.
echo  Por favor espera, la primera vez puede tardar unos minutos.
echo  El sistema se iniciara en unos segundos.
echo.
echo  1. Abre tu navegador de internet.
echo  2. Entra a: http://localhost:5000
echo.
echo  IMPORTANTE: No cierres esta ventana negra.
echo -------------------------------------------------------
echo.
docker-compose up --build
pause
