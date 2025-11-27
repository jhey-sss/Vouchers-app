#!/usr/bin/env python3
"""
SysVouche - Sistema de Gestión de Comprobantes SUNAT
Punto de entrada de la aplicación
"""
import os
import sys

# Asegurarse de que el directorio raíz esté en el path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.client_ruc import ClientRUC
from app.models.boleta import Boleta
from app.models.archivo import Archivo

# Importar función de zona horaria
from app.utils.timezone_utils import get_peru_now

print(f"📁 Carpeta actual: {os.getcwd()}")

# Crear la aplicación
app = create_app()

# Configurar directorios
BASE_STORAGE = app.config.get('BASE_STORAGE_PATH', 'storage')
TEMP_UPLOAD = app.config.get('TEMP_UPLOAD_PATH', 'temp')
LOG_DIR = app.config.get('LOG_DIR', 'logs')

# Crear directorios si no existen
os.makedirs(BASE_STORAGE, exist_ok=True)
os.makedirs(TEMP_UPLOAD, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# Crear tablas de base de datos si no existen
with app.app_context():
    try:
        db.create_all()
        print("Base de datos conectada exitosamente")
        print("Tablas creadas/verificadas")
    except Exception as e:
        print(f"Error creando tablas: {e}")

# Mostrar configuración
print("\n Configuración actual:")
print(f"- Modo DEBUG: {app.config.get('DEBUG')}")
print(f"- Base de datos: {app.config.get('SQLALCHEMY_DATABASE_URI')}")
print(f"- Almacenamiento: {os.path.abspath(BASE_STORAGE)}")
print(f"- Temporal: {os.path.abspath(TEMP_UPLOAD)}")
print(f"- Zona horaria: Perú (UTC-5) - Hora actual: {get_peru_now()}")

if __name__ == '__main__':
    print("\n Ejecutando servidor...")
    print("La aplicación estará disponible en: http://localhost:5000")
    print("API disponible en: http://localhost:5000/api/")
    print("Presiona Ctrl+C para detener el servidor\n")
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )
