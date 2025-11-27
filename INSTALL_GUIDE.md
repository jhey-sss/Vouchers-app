# 🚀 Guía Rápida de Instalación

## Sistema de Gestión de Boletas v4.1

---

## 🐧 Linux (Ubuntu/Debian/Raspberry Pi OS/ARM64)

### Instalación Automática (Recomendada)

```bash
# 1. Descargar el script
wget https://raw.githubusercontent.com/tu-repo/boletas/main/install_dependencies.sh

# O si ya lo tienes en tu proyecto:
cd tu-proyecto

# 2. Dar permisos de ejecución
chmod +x install_dependencies.sh

# 3. Ejecutar como root
sudo bash install_dependencies.sh

# 4. El script instalará automáticamente:
#    ✓ Python 3.11
#    ✓ Tesseract OCR (español + inglés)
#    ✓ Poppler (PDFs)
#    ✓ ExifTool, ImageMagick, Inkscape
#    ✓ MySQL Client
#    ✓ Todas las dependencias del sistema

# 5. Crear entorno virtual
python3.11 -m venv venv
source venv/bin/activate

# 6. Instalar dependencias Python
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

# 7. Configurar base de datos y .env
cp .env.example .env
nano .env  # Editar configuración

# 8. Ejecutar migraciones
flask db upgrade

# 9. Iniciar aplicación
gunicorn -c gunicorn_config.py app:app
```

### Instalación Manual

Si prefieres instalar manualmente:

```bash
# Python y herramientas
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-dev python3-pip python3.11-venv \
    build-essential cmake pkg-config git

# Tesseract OCR
sudo apt-get install -y tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng libtesseract-dev

# Poppler
sudo apt-get install -y poppler-utils libpoppler-cpp-dev

# Librerías XML e imágenes
sudo apt-get install -y libxml2-dev libxslt1-dev zlib1g-dev \
    libjpeg-dev libpng-dev libtiff-dev libwebp-dev libheif-dev

# BLAS/LAPACK (ARM64 optimizado)
sudo apt-get install -y libopenblas-dev liblapack-dev gfortran

# Otras herramientas
sudo apt-get install -y libmagic1 libmagic-dev libcairo2-dev \
    exiftool unrar-free p7zip-full imagemagick inkscape

# MySQL
sudo apt-get install -y mysql-client libmysqlclient-dev

# Continuar con pasos 5-9 de arriba
```

---

## 🪟 Windows

### Instalación Automática (Recomendada)

```powershell
# 1. Abrir PowerShell como ADMINISTRADOR

# 2. Navegar al directorio del proyecto
cd C:\ruta\a\tu\proyecto

# 3. Ejecutar script de instalación
powershell -ExecutionPolicy Bypass -File install_dependencies_windows.ps1

# El script instalará automáticamente:
#    ✓ Tesseract OCR (interactivo - seguir instrucciones)
#    ✓ Poppler
#    ✓ ExifTool
#    ✓ Verificará Python

# 4. REINICIAR PowerShell

# 5. Crear entorno virtual
python -m venv venv
venv\Scripts\activate

# 6. Instalar dependencias Python
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

# 7. Configurar .env
copy .env.example .env
notepad .env  # Editar configuración

# 8. Ejecutar migraciones
flask db upgrade

# 9. Iniciar aplicación
waitress-serve --port=8000 app:app
```

### Instalación Manual

Si el script no funciona o prefieres instalar manualmente:

**1. Python 3.11+**
- Descargar: https://www.python.org/downloads/
- ⚠️ Marcar "Add Python to PATH" durante instalación

**2. Tesseract OCR**
- Descargar: https://github.com/UB-Mannheim/tesseract/wiki
- Durante instalación:
  - ✓ Marcar "Spanish language data"
  - ✓ Marcar "English language data"
  - ✓ Marcar "Add to system PATH"

**3. Poppler**
- Descargar: https://github.com/oschwartz10612/poppler-windows/releases
- Extraer a `C:\poppler`
- Agregar `C:\poppler\bin` a PATH del sistema

**4. ExifTool (opcional)**
- Descargar: https://exiftool.org/
- Extraer a `C:\exiftool`
- Renombrar `exiftool(-k).exe` a `exiftool.exe`
- Agregar `C:\exiftool` a PATH

**5. Visual C++ Build Tools** (si hay errores al instalar paquetes)
- Descargar: https://visualstudio.microsoft.com/visual-cpp-build-tools/
- Instalar: "Desktop development with C++"

Continuar con pasos 5-9 de arriba.

---

## 🐳 Docker (Multiplataforma)

### Opción 1: Docker Compose (Recomendado)

```bash
# 1. Clonar repositorio
git clone https://github.com/tu-repo/boletas.git
cd boletas

# 2. Configurar .env
cp .env.example .env
nano .env  # Editar valores

# 3. Iniciar servicios
docker-compose up -d

# 4. Ver logs
docker-compose logs -f

# 5. Aplicar migraciones
docker-compose exec web flask db upgrade

# La aplicación estará disponible en:
# http://localhost:8000
```

### Opción 2: Docker Manual

```bash
# Build
docker build -t boletas:latest .

# Run
docker run -d \
    --name boletas \
    -p 8000:8000 \
    -v $(pwd)/storage:/app/storage \
    -v $(pwd)/logs:/app/logs \
    -e DATABASE_URL=mysql+pymysql://user:pass@host/db \
    boletas:latest

# Logs
docker logs -f boletas
```

---

## ✅ Verificar Instalación

### Linux/Mac:

```bash
# Activar entorno
source venv/bin/activate

# Verificar instalación
python << 'EOF'
import sys, platform
print(f"Python: {sys.version}")
print(f"Plataforma: {platform.system()} {platform.machine()}")

modules = {
    'cv2': 'OpenCV',
    'pytesseract': 'Tesseract',
    'PIL': 'Pillow',
    'numpy': 'NumPy',
    'lxml': 'lxml',
    'flask': 'Flask',
    'pymysql': 'PyMySQL'
}

print("\nMódulos:")
for module, name in modules.items():
    try:
        __import__(module)
        print(f"✓ {name}")
    except:
        print(f"✗ {name}")
EOF
```

### Windows:

```powershell
# Activar entorno
venv\Scripts\activate

# Verificar instalación
python -c "import sys, platform; print(f'Python: {sys.version}'); print(f'Plataforma: {platform.system()} {platform.machine()}')"

# Verificar Tesseract
tesseract --version

# Verificar Poppler
pdftotext -v

# Verificar módulos Python
python -c "import cv2, pytesseract, PIL, numpy, lxml, flask, pymysql; print('✓ Todos los módulos instalados')"
```

---

## 🔧 Solución de Problemas Comunes

### Error: "numpy version conflict with opencv"

```bash
# Solución: Usar versiones compatibles
pip uninstall numpy opencv-python-headless -y
pip install numpy==1.26.4 opencv-python-headless==4.10.0.84
```

### Error: "mysqlclient install failed" (Windows)

```bash
# Solución: Usar solo PyMySQL
# Editar requirements.txt, comentar línea de mysqlclient
pip install PyMySQL
```

### Error: "lxml install failed"

**Linux:**
```bash
sudo apt-get install libxml2-dev libxslt1-dev
pip install lxml
```

**Windows:**
```powershell
# Instalar Visual C++ Build Tools primero
# Luego: pip install lxml
```

### Error: "Tesseract not found"

**Linux:**
```bash
# Configurar variable de entorno
export TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
```

**Windows:**
```powershell
# Agregar a PATH del sistema:
# C:\Program Files\Tesseract-OCR
```

---

## 📊 Configuración de Base de Datos

### MySQL Local

```bash
# Crear base de datos
mysql -u root -p
CREATE DATABASE boletas_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'boletas_user'@'localhost' IDENTIFIED BY 'tu_password';
GRANT ALL PRIVILEGES ON boletas_db.* TO 'boletas_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;

# Configurar en .env
DATABASE_URL=mysql+pymysql://boletas_user:tu_password@localhost/boletas_db
```

### Docker MySQL

```bash
# Ya está configurado en docker-compose.yml
# Solo ajustar variables en .env si es necesario
```

---

## 🚀 Iniciar Aplicación

### Desarrollo

```bash
# Linux/Mac
source venv/bin/activate
flask run --host=0.0.0.0 --port=5000

# Windows
venv\Scripts\activate
flask run --host=0.0.0.0 --port=5000
```

### Producción

```bash
# Linux con Gunicorn
gunicorn -c gunicorn_config.py app:app

# Windows con Waitress
waitress-serve --port=8000 app:app

# Docker
docker-compose up -d
```

---

## 📞 Soporte

- **Issues:** https://github.com/tu-repo/boletas/issues
- **Documentación:** https://github.com/tu-repo/boletas/wiki
- **Email:** tu-email@ejemplo.com

---

**¡Feliz gestión de boletas! 🎉**
