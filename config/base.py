import os
import logging

logger = logging.getLogger(__name__)

class Config:
    """Configuración base de la aplicación"""
    
    # Configuración de base de datos
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'mysql+pymysql://root:password@localhost/boletas_db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Configuración de archivos - CORREGIDO para multiplataforma
    BASE_STORAGE_PATH = os.environ.get('BASE_STORAGE_PATH') or os.path.join(os.getcwd(), 'storage')
    TEMP_UPLOAD_PATH = os.environ.get('TEMP_UPLOAD_PATH') or os.path.join(os.getcwd(), 'temp')
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_FILE_SIZE', 50 * 1024 * 1024))
    
    # Configuración de seguridad
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'clave-de-desarrollo-cambiar-en-produccion'
    
    # Archivos permitidos
    ALLOWED_EXTENSIONS = {
        '.pdf', '.xml', '.cdr', '.zip', '.rar', '.7z',
        '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif', '.webp'
    }
    
    # Configuración de desarrollo
    DEBUG = os.environ.get('FLASK_DEBUG', '1') == '1'
    TESTING = False

    @classmethod
    def validate_config(cls):
        """Validar que la configuración sea correcta"""
        required_vars = ['DATABASE_URL', 'SECRET_KEY']
        missing = [var for var in required_vars if not os.environ.get(var)]
        
        if missing:
            logger.warning(f"Variables de entorno faltantes: {missing}")
        
        # Validar rutas
        paths_to_check = [cls.BASE_STORAGE_PATH, cls.TEMP_UPLOAD_PATH]
        for path in paths_to_check:
            if not os.path.exists(path):
                os.makedirs(path, exist_ok=True)
                logger.info(f"Directorio creado: {path}")