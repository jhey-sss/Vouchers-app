from flask import Blueprint, send_file, jsonify, request
from app.models import Archivo
import os
import logging

# Crear blueprint para las rutas de archivos
files_bp = Blueprint('files', __name__)

# Configurar logging
logger = logging.getLogger(__name__)

@files_bp.route('/view-file/<int:archivo_id>', methods=['GET'])
def view_file(archivo_id):
    """
    Endpoint para visualizar un archivo directamente en el navegador
    
    Método: GET
    URL: /api/view-file/<id>
    
    Parámetros:
    - archivo_id: ID del archivo en la base de datos
    
    Retorna:
    - El archivo para visualización directa
    """
    try:
        # Buscar el archivo en la base de datos
        archivo = Archivo.query.get(archivo_id)
        
        if not archivo:
            return jsonify({
                'error': f'Archivo con ID {archivo_id} no encontrado en la base de datos'
            }), 404
        
        # Verificar que el archivo existe físicamente
        if not os.path.exists(archivo.ruta_nas):
            logger.error(f"Archivo no encontrado en el sistema: {archivo.ruta_nas}")
            return jsonify({
                'error': 'Archivo no encontrado en el sistema de almacenamiento'
            }), 404
        
        # Servir el archivo para visualización
        return send_file(
            archivo.ruta_nas,
            as_attachment=False,  # Para visualización directa, no descarga
            download_name=archivo.nombre_archivo
        )
        
    except Exception as e:
        logger.error(f"Error en view_file: {str(e)}")
        return jsonify({
            'error': f'Error sirviendo archivo: {str(e)}'
        }), 500

@files_bp.route('/download-file/<int:archivo_id>', methods=['GET'])
def download_file(archivo_id):
    """
    Endpoint para descargar un archivo
    
    Método: GET
    URL: /api/download-file/<id>
    
    Parámetros:
    - archivo_id: ID del archivo en la base de datos
    
    Retorna:
    - El archivo para descarga
    """
    try:
        # Buscar el archivo en la base de datos
        archivo = Archivo.query.get(archivo_id)
        
        if not archivo:
            return jsonify({
                'error': f'Archivo con ID {archivo_id} no encontrado en la base de datos'
            }), 404
        
        # Verificar que el archivo existe físicamente
        if not os.path.exists(archivo.ruta_nas):
            logger.error(f"Archivo no encontrado en el sistema: {archivo.ruta_nas}")
            return jsonify({
                'error': 'Archivo no encontrado en el sistema de almacenamiento'
            }), 404
        
        # Servir el archivo para descarga
        return send_file(
            archivo.ruta_nas,
            as_attachment=True,  # Forzar descarga
            download_name=archivo.nombre_archivo
        )
        
    except Exception as e:
        logger.error(f"Error en download_file: {str(e)}")
        return jsonify({
            'error': f'Error descargando archivo: {str(e)}'
        }), 500