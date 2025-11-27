import os
from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.exceptions import RequestEntityTooLarge

# Cargar variables de entorno lo antes posible (para que config pueda leerlas)
from dotenv import load_dotenv
load_dotenv()

# Forzar uso de PyMySQL como reemplazo de MySQLdb
import pymysql
pymysql.install_as_MySQLdb()

print("Carpeta actual (cwd):", os.getcwd())

# Inicializar extensiones
db = SQLAlchemy()
migrate = Migrate()

def create_app(config_class=None):
    """Función factory para crear la aplicación Flask"""
    # ruta del directorio donde está este archivo (app/)
    current_dir = os.path.dirname(__file__)
    # raíz del proyecto (un nivel arriba de app/)
    project_root = os.path.abspath(os.path.join(current_dir, '..'))
    # ruta absoluta a la carpeta static en la raíz del proyecto
    static_path = os.path.join(project_root, 'static')
    # ruta absoluta a la carpeta templates (tal como la tenías)
    templates_path = os.path.join(project_root, 'templates')

    # Crear instancia de Flask forzando static_folder a la raíz del proyecto
    app = Flask(
        __name__,
        template_folder=templates_path,
        static_folder=static_path,
        static_url_path='/static'
    )

    # Debug prints para verificar rutas en consola
    print(">>> Flask app root:", project_root)
    print(">>> Flask template_folder:", app.template_folder)
    print(">>> Flask static_folder:", app.static_folder)
    print(">>> Flask static_url_path:", app.static_url_path)

    # Si no se pasa una clase de configuración, importarla aquí (después de load_dotenv)
    if config_class is None:
        from config.development import DevelopmentConfig
        config_class = DevelopmentConfig

    # Cargar configuración
    app.config.from_object(config_class)

    # Mostrar la URL de la BD para debug (temporal)
    print(">>> DATABASE_URL cargada:", app.config.get("SQLALCHEMY_DATABASE_URI"))

    # Inicializar extensiones con la app
    db.init_app(app)
    migrate.init_app(app, db)

    # Registrar blueprints originales (rutas de la API)
    from app.api.upload import upload_bp
    from app.api.boletas import boletas_bp
    from app.api.files import files_bp
    from app.api.utils import utils_bp

    app.register_blueprint(upload_bp, url_prefix='/api')
    app.register_blueprint(boletas_bp, url_prefix='/api')
    app.register_blueprint(files_bp, url_prefix='/api')
    app.register_blueprint(utils_bp, url_prefix='/api')

    # Registrar nuevas blueprints (NUEVAS APIs CRUD)
    from app.api.client_ruc_api import client_ruc_bp
    from app.api.archivos_api import archivos_bp
    from app.api.search_api import search_bp

    app.register_blueprint(client_ruc_bp, url_prefix='/api')
    app.register_blueprint(archivos_bp, url_prefix='/api')
    app.register_blueprint(search_bp, url_prefix='/api')

    @app.route('/')
    def index():
        """Página principal"""
        return render_template('index.html')

    @app.route('/upload')
    def upload_page():
        """Página de subida de archivos"""
        return render_template('upload.html')

    @app.route('/search')
    def search_page():
        """Página de búsqueda"""
        return render_template('search.html')

    # ELIMINADO: Ruta /stats - Ya no se necesita estadísticas

    @app.route('/static-test')
    def _static_test():
        try:
            return app.send_static_file('css/app.css')
        except Exception as e:
            return f"Error sirviendo static/css/app.css: {e}", 500

    # Crear directorios necesarios para almacenamiento
    os.makedirs(app.config.get('BASE_STORAGE_PATH', 'storage'), exist_ok=True)
    os.makedirs(app.config.get('TEMP_UPLOAD_PATH', 'temp'), exist_ok=True)

    # Handler para peticiones demasiado grandes (MAX_CONTENT_LENGTH)
    @app.errorhandler(RequestEntityTooLarge)
    def handle_request_entity_too_large(error):
        app.logger.warning(f"RequestEntityTooLarge: content_length={request.content_length}")
        return jsonify({
            'error': 'El archivo es demasiado grande. Límite excedido.',
            'max_content_length': app.config.get('MAX_CONTENT_LENGTH')
        }), 413

    return app
