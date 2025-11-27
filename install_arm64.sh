#!/bin/bash
#
# Script de instalación automatizado para SysVouche
# Compatible con Linux ARM64 (Raspberry Pi, etc.)
#
# Uso: sudo bash install_arm64.sh
#

set -e  # Salir si hay algún error

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}"
echo "=================================================="
echo " SysVouche - Instalador Automático"
echo " Compatible con Linux ARM64"
echo "=================================================="
echo -e "${NC}"

# Verificar si se ejecuta como root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}Por favor ejecuta este script como root o con sudo${NC}"
    exit 1
fi

# Detectar arquitectura
ARCH=$(uname -m)
echo -e "${YELLOW}Arquitectura detectada: ${ARCH}${NC}"

if [[ "$ARCH" != "aarch64" && "$ARCH" != "arm64" && "$ARCH" != "x86_64" ]]; then
    echo -e "${YELLOW}Advertencia: Arquitectura no probada. Se recomienda ARM64 o x86_64${NC}"
    read -p "¿Desea continuar de todos modos? (s/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Ss]$ ]]; then
        exit 1
    fi
fi

# Paso 1: Actualizar sistema
echo -e "${GREEN}[1/10] Actualizando sistema...${NC}"
apt update
apt upgrade -y

# Paso 2: Instalar dependencias del sistema
echo -e "${GREEN}[2/10] Instalando dependencias del sistema...${NC}"
apt install -y \
    python3 \
    python3-pip \
    python3-venv \
    python3-dev \
    build-essential \
    tesseract-ocr \
    tesseract-ocr-spa \
    tesseract-ocr-eng \
    poppler-utils \
    libmagic1 \
    libmariadb-dev \
    pkg-config \
    git \
    curl \
    wget

# Paso 3: Instalar y configurar MariaDB
echo -e "${GREEN}[3/10] Instalando MariaDB...${NC}"
apt install -y mariadb-server mariadb-client

# Iniciar MariaDB
systemctl start mariadb
systemctl enable mariadb

# Paso 4: Configurar base de datos
echo -e "${GREEN}[4/10] Configurando base de datos...${NC}"
read -p "Ingresa la contraseña para el usuario 'sysvouche' de MySQL: " DBPASS

mysql -u root <<MYSQL_SCRIPT
CREATE DATABASE IF NOT EXISTS sysvouche CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'sysvouche'@'localhost' IDENTIFIED BY '${DBPASS}';
GRANT ALL PRIVILEGES ON sysvouche.* TO 'sysvouche'@'localhost';
FLUSH PRIVILEGES;
MYSQL_SCRIPT

echo -e "${GREEN}Base de datos 'sysvouche' creada exitosamente${NC}"

# Paso 5: Configurar directorio de la aplicación
echo -e "${GREEN}[5/10] Configurando directorio de aplicación...${NC}"
APP_DIR="/opt/sysvouche"
mkdir -p $APP_DIR
cd $APP_DIR

# Copiar archivos si no estamos ya en el directorio
if [ "$PWD" != "$APP_DIR" ]; then
    echo "Copiando archivos al directorio de instalación..."
    # Asumiendo que el script se ejecuta desde el directorio del proyecto
    SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
    cp -r $SCRIPT_DIR/* $APP_DIR/
fi

# Paso 6: Crear entorno virtual
echo -e "${GREEN}[6/10] Creando entorno virtual de Python...${NC}"
python3 -m venv venv
source venv/bin/activate

# Paso 7: Instalar dependencias de Python
echo -e "${GREEN}[7/10] Instalando dependencias de Python...${NC}"
pip install --upgrade pip setuptools wheel
pip install -r requirements_arm64.txt

# Paso 8: Configurar archivo .env
echo -e "${GREEN}[8/10] Configurando variables de entorno...${NC}"

# Generar SECRET_KEY aleatoria
SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')

cat > .env <<EOF
# Base de datos
DATABASE_URL=mysql://sysvouche:${DBPASS}@localhost/sysvouche

# Rutas de almacenamiento
BASE_STORAGE_PATH=${APP_DIR}/storage
TEMP_UPLOAD_PATH=${APP_DIR}/temp

# Configuración Flask
FLASK_ENV=production
SECRET_KEY=${SECRET_KEY}
DEBUG=False

# Límites de carga
MAX_FILE_SIZE=52428800
MAX_CONTENT_LENGTH=52428800
EOF

echo -e "${GREEN}Archivo .env creado exitosamente${NC}"

# Paso 9: Crear directorios necesarios
echo -e "${GREEN}[9/10] Creando directorios de almacenamiento...${NC}"
mkdir -p storage
mkdir -p temp
mkdir -p logs

# Configurar permisos
chown -R www-data:www-data storage temp logs
chmod -R 755 storage temp logs

# Aplicar migraciones de base de datos
echo -e "${GREEN}[10/10] Aplicando migraciones de base de datos...${NC}"
export FLASK_APP=run.py
flask db upgrade

# Crear servicio systemd
echo -e "${GREEN}Creando servicio systemd...${NC}"
cat > /etc/systemd/system/sysvouche.service <<EOF
[Unit]
Description=SysVouche - Sistema de Gestión de Comprobantes SUNAT
After=network.target mariadb.service

[Service]
Type=notify
User=www-data
Group=www-data
WorkingDirectory=${APP_DIR}
Environment="PATH=${APP_DIR}/venv/bin"
ExecStart=${APP_DIR}/venv/bin/gunicorn -c ${APP_DIR}/gunicorn_config.py run:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Recargar systemd
systemctl daemon-reload
systemctl enable sysvouche

echo -e "${GREEN}"
echo "=================================================="
echo " ✓ Instalación completada exitosamente"
echo "=================================================="
echo -e "${NC}"

echo -e "${YELLOW}Para iniciar el servicio:${NC}"
echo "  sudo systemctl start sysvouche"
echo ""
echo -e "${YELLOW}Para ver el estado:${NC}"
echo "  sudo systemctl status sysvouche"
echo ""
echo -e "${YELLOW}Para ver los logs:${NC}"
echo "  sudo journalctl -u sysvouche -f"
echo ""
echo -e "${YELLOW}La aplicación estará disponible en:${NC}"
echo "  http://localhost:8000"
echo ""
echo -e "${YELLOW}Credenciales de base de datos:${NC}"
echo "  Usuario: sysvouche"
echo "  Contraseña: ${DBPASS}"
echo "  Base de datos: sysvouche"
echo ""
echo -e "${GREEN}¡Instalación completada!${NC}"
