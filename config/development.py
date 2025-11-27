from .base import Config
import os

class DevelopmentConfig(Config):
    DEBUG = True
    TESTING = False  # CAMBIADO de True a False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Configuración específica de desarrollo
    BASE_STORAGE_PATH = os.getenv("BASE_STORAGE_PATH", os.path.join(os.getcwd(), 'storage'))
    TEMP_UPLOAD_PATH = os.getenv("TEMP_UPLOAD_PATH", os.path.join(os.getcwd(), 'temp'))