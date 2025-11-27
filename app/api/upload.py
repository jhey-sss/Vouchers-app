from flask import Blueprint, request, jsonify, current_app
from app.services import BoletaService
import logging
import os
from werkzeug.utils import secure_filename
from werkzeug.datastructures import FileStorage

upload_bp = Blueprint('upload', __name__)
logger = logging.getLogger(__name__)

# Configuración ACTUALIZADA - Ahora incluye imágenes
ALLOWED_EXTENSIONS = {
    # Documentos
    '.pdf', '.xml', '.cdr',
    # Imágenes - ACTUALIZADO con más formatos
    '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif', '.webp',
    # Comprimidos
    '.zip', '.rar', '.7z'
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
MAX_TOTAL_FILES = 100

def allowed_file(filename):
    """Valida que el archivo sea seguro y tenga extensión permitida"""
    if not filename or filename.strip() == '':
        return False
    # No rechazamos nombres con espacios o caracteres no-ASCII aquí; se
    # normalizará el nombre usando `secure_filename` al guardar en disco.
    ext = os.path.splitext(filename)[1].lower()
    return ext in ALLOWED_EXTENSIONS

def get_client_ip():
    """Obtiene la IP real del cliente considerando proxies"""
    if 'HTTP_X_FORWARDED_FOR' in request.environ:
        ip_list = request.environ['HTTP_X_FORWARDED_FOR'].split(',')
        user_ip = ip_list[0].strip()
    else:
        user_ip = request.remote_addr
    return user_ip

@upload_bp.route('/upload', methods=['POST'])
def upload_files():
    """
    Endpoint para subir archivos de boletas
    
    ACTUALIZADO: Ahora soporta archivos de imagen (JPG, PNG, etc.)
    """
    try:
        # Diagnostics: log headers and content length to help debug multipart issues
        try:
            logger.debug(f"Upload request Content-Type: {request.headers.get('Content-Type')}")
            logger.debug(f"Upload request content_length: {request.content_length}")
            logger.debug(f"Upload request mimetype: {request.mimetype}")
            logger.debug(f"Form keys: {list(request.form.keys())}")
            logger.debug(f"Files keys: {list(request.files.keys())}")
        except Exception as _:
            logger.debug("No se pudieron obtener algunos headers de la petición")

        # Verificar que se enviaron archivos
        if 'files' not in request.files:
            # Devolver información diagnóstica para resolver problema de multipart
            return jsonify({
                'error': 'No se enviaron archivos. Use el campo "files"',
                'diagnostics': {
                    'content_type': request.headers.get('Content-Type'),
                    'content_length': request.content_length,
                    'form_keys': list(request.form.keys()),
                    'files_keys': list(request.files.keys())
                }
            }), 400
        
        # Obtener lista de archivos
        files = request.files.getlist('files')
        
        # Validar archivos recibidos
        if not files:
            return jsonify({'error': 'No se recibieron archivos'}), 400
        
        # Validar cantidad de archivos
        if len(files) > MAX_TOTAL_FILES:
            return jsonify({
                'error': f'Demasiados archivos. Máximo permitido: {MAX_TOTAL_FILES}'
            }), 400
        
        # Filtrar y validar archivos
        valid_files = []
        invalid_files = []
        
        for file in files:
            if not file or file.filename == '':
                continue
                
            if not allowed_file(file.filename):
                invalid_files.append(file.filename)
                continue
                
            # Validar tamaño del archivo (leer desde la configuración si está disponible)
            try:
                max_size = int(current_app.config.get('MAX_CONTENT_LENGTH', MAX_FILE_SIZE))
            except Exception:
                max_size = MAX_FILE_SIZE

            try:
                # `file` es un FileStorage; usar seek/tell para conocer tamaño
                file.seek(0, os.SEEK_END)
                file_size = file.tell()
                file.seek(0)
            except Exception:
                # Fallback si no se puede medir: aceptar y que el servicio falle luego
                file_size = 0

            if max_size and file_size and file_size > max_size:
                invalid_files.append(f"{file.filename} (tamaño excedido)")
                continue
                
            valid_files.append(file)
        
        if invalid_files:
            logger.warning(f"Archivos rechazados: {invalid_files}")
        
        if not valid_files:
            return jsonify({
                'error': 'No hay archivos válidos para procesar',
                'invalid_files': invalid_files,
                'allowed_extensions': list(ALLOWED_EXTENSIONS)
            }), 400
        
        # Obtener IP del usuario
        user_ip = get_client_ip()
        logger.info(f"Subida iniciada desde IP: {user_ip}, archivos: {len(valid_files)}")

        # Log filenames received for easier debugging
        try:
            received_names = [f.filename for f in valid_files]
            logger.debug(f"Archivos válidos antes de procesar: {received_names}")
        except Exception:
            pass
        
        # Inicializar servicio
        boleta_service = BoletaService()
        
        # Procesar archivos válidos
        results = boleta_service.process_uploaded_files(valid_files, user_ip)
        
        # Validar respuesta del servicio
        if not isinstance(results, dict):
            logger.error("Servicio devolvió respuesta inválida")
            return jsonify({'error': 'Error en el procesamiento'}), 500
        
        # Asegurar estructura de respuesta
        success_list = results.get('success', [])
        errors_list = results.get('errors', [])
        warnings_list = results.get('warnings', [])
        total_processed = results.get('total_processed', 0)
        
        if not isinstance(success_list, list):
            success_list = []
        if not isinstance(errors_list, list):
            errors_list = []
        if not isinstance(warnings_list, list):
            warnings_list = []
        if not isinstance(total_processed, int):
            total_processed = len(valid_files)
        
        # Preparar respuesta
        response_data = {
            'message': 'Procesamiento completado',
            'total_received': len(files),
            'total_processed': total_processed,
            'successful_uploads': len(success_list),
            'failed_uploads': len(errors_list),
            'warnings': len(warnings_list),
            'rejected_files': invalid_files,
            'details': {
                'success': success_list,
                'errors': errors_list,
                'warnings': warnings_list
            }
        }
        
        logger.info(
            f"Procesamiento completado: {len(success_list)} éxitos, "
            f"{len(errors_list)} errores, {len(warnings_list)} advertencias"
        )
        
        # Determinar código de respuesta apropiado
        if len(success_list) > 0:
            return jsonify(response_data), 200
        elif len(errors_list) > 0:
            return jsonify(response_data), 207  # Multi-Status
        else:
            return jsonify(response_data), 400
        
    except Exception as e:
        logger.error(f"Error crítico en upload_files: {str(e)}", exc_info=True)
        return jsonify({
            'error': 'Error interno del servidor. Por favor, intente más tarde.',
            'details': str(e) if logger.level == logging.DEBUG else None
        }), 500