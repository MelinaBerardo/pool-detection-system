#!/bin/bash
# Detener el script si hay errores graves
set -e

# Limpiar la pantalla para que se vea prolijo
clear

echo "======================================================="
echo "   🏊  SISTEMA DE DETECCIÓN DE PILETAS - POOL DETECTED"
echo "======================================================="
echo ""
echo "Asegúrate de tener Docker Desktop abierto."
echo ""
echo "⏳ Iniciando el servidor, por favor espera unos segundos..."
echo ""

# Detectar versión de Docker (para evitar el error del guion)
CMD="docker-compose"
if ! command -v docker-compose &> /dev/null; then
    CMD="docker compose"
fi

# Mensaje amigable PREVIO al arranque
echo "-------------------------------------------------------"
echo "✅  ¡TODO LISTO!"
echo ""
echo "👉  Para usar la app, abre este link en tu navegador:"
echo "    http://localhost:5000"
echo ""
echo "⚠️   NOTA: No cierres esta ventana mientras uses"
echo "    el sistema. Para apagarlo, presiona Ctrl + C."
echo "-------------------------------------------------------"
echo ""
echo "Cargando logs del sistema..."
echo ""

# Ejecutar el comando detectado
$CMD up