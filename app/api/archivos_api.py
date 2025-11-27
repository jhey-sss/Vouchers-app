"""
API CRUD para gestión de archivos
Incluye endpoints para editar, eliminar, dar de baja/alta archivos
"""

from flask import Blueprint, request, jsonify
from app import db
from app.models import Archivo, Boleta
from app.utils.timezone_utils import get_peru_now
import logging
import os

archivos_bp = Blueprint('archivos', __name__)
logger = logging.getLogger(__name__)

@archivos_bp.route('/archivos', methods=['GET'])
def get_archivos():
    """
    Obtener lista de archivos con filtros opcionales
    
    Query params:
    - activo: filtrar por estado (true/false/all)
    - categoria: filtrar por categoría (documento/imagen/comprimido)
    - tipo: filtrar por tipo de archivo (.pdf, .xml, etc)
    - boleta_id: filtrar por boleta específica
    """
    try:
        query = Archivo.query
        
        # Filtro por estado activo
        estado_activo = request.args.get('activo', 'true').lower()
        if estado_activo != 'all':
            activo = estado_activo == 'true'
            query = query.filter_by(activo=activo)
        
        # Filtro por categoría
        categoria = request.args.get('categoria')
        if categoria and categoria in [Archivo.CATEGORIA_DOCUMENTO, Archivo.CATEGORIA_IMAGEN, Archivo.CATEGORIA_COMPRIMIDO]:
            query = query.filter_by(categoria_archivo=categoria)
        
        # Filtro por tipo de archivo
        tipo = request.args.get('tipo')
        if tipo:
            query = query.filter_by(tipo_archivo=tipo)
        
        # Filtro por boleta
        boleta_id = request.args.get('boleta_id')
        if boleta_id:
            query = query.filter_by(boleta_id=int(boleta_id))
        
        archivos = query.order_by(Archivo.fecha_subida.desc()).all()
        
        return jsonify({
            'success': True,
            'total': len(archivos),
            'archivos': [archivo.to_dict() for archivo in archivos]
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo archivos: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al obtener archivos'
        }), 500

@archivos_bp.route('/archivos/<int:archivo_id>', methods=['GET'])
def get_archivo(archivo_id):
    """Obtener información de un archivo específico"""
    try:
        archivo = Archivo.query.get_or_404(archivo_id)
        return jsonify({
            'success': True,
            'archivo': archivo.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo archivo {archivo_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Archivo no encontrado'
        }), 404

@archivos_bp.route('/archivos/<int:archivo_id>', methods=['PUT'])
def update_archivo(archivo_id):
    """
    Actualizar información de un archivo
    
    Body JSON:
    {
        "nombre_archivo": "nuevo_nombre.pdf"
    }
    """
    try:
        archivo = Archivo.query.get_or_404(archivo_id)
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No se enviaron datos para actualizar'
            }), 400
        
        # Actualizar nombre del archivo si se proporciona
        if 'nombre_archivo' in data:
            nuevo_nombre = data['nombre_archivo'].strip()
            if nuevo_nombre:
                # Validar que mantenga la extensión correcta
                extension_actual = os.path.splitext(archivo.nombre_archivo)[1]
                extension_nueva = os.path.splitext(nuevo_nombre)[1]
                
                if extension_nueva.lower() != extension_actual.lower():
                    return jsonify({
                        'success': False,
                        'error': f'La nueva extensión debe ser {extension_actual}'
                    }), 400
                
                archivo.nombre_archivo = nuevo_nombre
        
        db.session.commit()
        
        logger.info(f"Archivo {archivo_id} actualizado")
        
        return jsonify({
            'success': True,
            'message': 'Archivo actualizado exitosamente',
            'archivo': archivo.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error actualizando archivo {archivo_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al actualizar archivo'
        }), 500

@archivos_bp.route('/archivos/<int:archivo_id>', methods=['DELETE'])
def delete_archivo(archivo_id):
    """Eliminar permanentemente un archivo (elimina el registro y el archivo físico)"""
    try:
        archivo = Archivo.query.get_or_404(archivo_id)
        ruta_archivo = archivo.ruta_nas
        
        # Eliminar archivo físico si existe
        if os.path.exists(ruta_archivo):
            try:
                os.remove(ruta_archivo)
                logger.info(f"Archivo físico eliminado: {ruta_archivo}")
            except Exception as e:
                logger.warning(f"No se pudo eliminar archivo físico: {str(e)}")
        
        # Eliminar registro de la base de datos
        db.session.delete(archivo)
        db.session.commit()
        
        logger.info(f"Archivo {archivo_id} eliminado permanentemente")
        
        return jsonify({
            'success': True,
            'message': 'Archivo eliminado exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error eliminando archivo {archivo_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al eliminar archivo'
        }), 500

@archivos_bp.route('/archivos/<int:archivo_id>/baja', methods=['POST','PUT'])
def dar_baja_archivo(archivo_id):
    """Dar de baja un archivo (inactivarlo sin eliminarlo)"""
    try:
        archivo = Archivo.query.get_or_404(archivo_id)
        
        if not archivo.activo:
            return jsonify({
                'success': False,
                'error': 'El archivo ya está dado de baja'
            }), 400
        
        archivo.dar_de_baja()
        db.session.commit()
        
        logger.info(f"Archivo {archivo_id} dado de baja")
        
        return jsonify({
            'success': True,
            'message': 'Archivo dado de baja exitosamente',
            'archivo': archivo.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de baja archivo {archivo_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de baja archivo'
        }), 500

@archivos_bp.route('/archivos/<int:archivo_id>/alta', methods=['POST','PUT'])
def dar_alta_archivo(archivo_id):
    """Dar de alta un archivo (reactivarlo)"""
    try:
        archivo = Archivo.query.get_or_404(archivo_id)
        
        if archivo.activo:
            return jsonify({
                'success': False,
                'error': 'El archivo ya está activo'
            }), 400
        
        archivo.dar_de_alta()
        db.session.commit()
        
        logger.info(f"Archivo {archivo_id} dado de alta")
        
        return jsonify({
            'success': True,
            'message': 'Archivo dado de alta exitosamente',
            'archivo': archivo.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de alta archivo {archivo_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de alta archivo'
        }), 500

@archivos_bp.route('/archivos/categorias', methods=['GET'])
def get_categorias():
    """Obtener lista de categorías de archivos disponibles"""
    return jsonify({
        'success': True,
        'categorias': [
            {
                'id': Archivo.CATEGORIA_DOCUMENTO,
                'nombre': 'Documentos',
                'extensiones': ['.pdf', '.xml', '.cdr']
            },
            {
                'id': Archivo.CATEGORIA_IMAGEN,
                'nombre': 'Imágenes',
                'extensiones': ['.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif', '.webp']
            },
            {
                'id': Archivo.CATEGORIA_COMPRIMIDO,
                'nombre': 'Archivos Comprimidos',
                'extensiones': ['.zip', '.rar', '.7z']
            }
        ]
    }), 200

@archivos_bp.route('/boletas', methods=['GET'])
def get_boletas():
    """
    Obtener lista de boletas con filtros opcionales
    
    Query params:
    - activo: filtrar por estado (true/false/all)
    - tipo_documento: filtrar por tipo (FAC, BV, RH, NC, ND, GR)
    - cliente_id: filtrar por cliente
    """
    try:
        query = Boleta.query
        
        # Filtro por estado activo
        estado_activo = request.args.get('activo', 'true').lower()
        if estado_activo != 'all':
            activo = estado_activo == 'true'
            query = query.filter_by(activo=activo)
        
        # Filtro por tipo de documento
        tipo_doc = request.args.get('tipo_documento')
        if tipo_doc:
            query = query.filter_by(tipo_documento=tipo_doc)
        
        # Filtro por cliente
        cliente_id = request.args.get('cliente_id')
        if cliente_id:
            query = query.filter_by(cliente_ruc_id=int(cliente_id))
        
        boletas = query.order_by(Boleta.fecha_emision.desc()).all()
        
        return jsonify({
            'success': True,
            'total': len(boletas),
            'boletas': [boleta.to_dict() for boleta in boletas]
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo boletas: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al obtener boletas'
        }), 500

@archivos_bp.route('/boletas/<int:boleta_id>/baja', methods=['POST','PUT'])
def dar_baja_boleta(boleta_id):
    """Dar de baja una boleta (inactiva la boleta y todos sus archivos)"""
    try:
        boleta = Boleta.query.get_or_404(boleta_id)
        
        if not boleta.activo:
            return jsonify({
                'success': False,
                'error': 'La boleta ya está dada de baja'
            }), 400
        
        boleta.dar_de_baja()
        db.session.commit()
        
        logger.info(f"Boleta {boleta_id} dada de baja con sus archivos")
        
        return jsonify({
            'success': True,
            'message': 'Boleta y sus archivos dados de baja exitosamente',
            'boleta': boleta.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de baja boleta {boleta_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de baja boleta'
        }), 500

@archivos_bp.route('/boletas/<int:boleta_id>/alta', methods=['POST','PUT'])
def dar_alta_boleta(boleta_id):
    """Dar de alta una boleta (reactiva la boleta y todos sus archivos)"""
    try:
        boleta = Boleta.query.get_or_404(boleta_id)
        
        if boleta.activo:
            return jsonify({
                'success': False,
                'error': 'La boleta ya está activa'
            }), 400
        
        boleta.dar_de_alta()
        db.session.commit()
        
        logger.info(f"Boleta {boleta_id} dada de alta con sus archivos")
        
        return jsonify({
            'success': True,
            'message': 'Boleta y sus archivos dados de alta exitosamente',
            'boleta': boleta.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de alta boleta {boleta_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de alta boleta'
        }), 500
