from flask import Blueprint, request, jsonify
from app.services import BoletaService
from app.models import ClientRUC, Boleta
from app import db
import logging

# Crear blueprint para las rutas de boletas
boletas_bp = Blueprint('boletas', __name__)

# Configurar logging
logger = logging.getLogger(__name__)


@boletas_bp.route('/boletas', methods=['GET'])
def get_boletas():
    """
    Endpoint para obtener lista de boletas con filtros opcionales
    
    Método: GET
    URL: /api/boletas
    
    Parámetros opcionales en la URL:
    - ruc: Filtrar por RUC específico
    - año: Filtrar por año
    - fecha_inicio: Filtrar desde fecha (formato: YYYY-MM-DD)
    - fecha_fin: Filtrar hasta fecha (formato: YYYY-MM-DD)
    - nombre_archivo: Buscar en nombres de archivo
    - tipo_archivo: Filtrar por tipo (.pdf, .xml, .cdr)
    
    Ejemplo: /api/boletas?ruc=20123456789&año=2024
    """
    try:
        boleta_service = BoletaService()
        
        # Obtener parámetros de filtrado de la URL
        filters = {}
        
        # Obtener cada parámetro si existe
        if request.args.get('ruc'):
            filters['ruc'] = request.args.get('ruc')
            
        if request.args.get('año'):
            try:
                filters['año'] = int(request.args.get('año'))
            except ValueError:
                return jsonify({'error': 'El año debe ser un número entero'}), 400
                
        if request.args.get('fecha_inicio'):
            filters['fecha_inicio'] = request.args.get('fecha_inicio')
            
        if request.args.get('fecha_fin'):
            filters['fecha_fin'] = request.args.get('fecha_fin')
            
        if request.args.get('nombre_archivo'):
            filters['nombre_archivo'] = request.args.get('nombre_archivo')
            
        if request.args.get('tipo_archivo'):
            filters['tipo_archivo'] = request.args.get('tipo_archivo')
        
        # Buscar boletas usando el servicio
        boletas = boleta_service.search_boletas(filters)
        
        return jsonify({
            'boletas': boletas,
            'total': len(boletas),
            'filters_applied': filters
        }), 200
        
    except Exception as e:
        logger.error(f"Error en get_boletas: {str(e)}")
        return jsonify({
            'error': f'Error interno del servidor: {str(e)}'
        }), 500


@boletas_bp.route('/clientes', methods=['GET'])
def get_clientes():
    """
    Endpoint para obtener lista de todos los clientes
    
    Método: GET
    URL: /api/clientes
    
    Retorna:
    - Lista de todos los clientes registrados
    """
    try:
        # Obtener todos los clientes de la base de datos
        clientes = ClientRUC.query.all()
        
        return jsonify({
            'clientes': [cliente.to_dict() for cliente in clientes],
            'total': len(clientes)
        }), 200
        
    except Exception as e:
        logger.error(f"Error en get_clientes: {str(e)}")
        return jsonify({
            'error': f'Error interno del servidor: {str(e)}'
        }), 500


@boletas_bp.route('/boletas/<int:boleta_id>/baja', methods=['POST'])
def dar_baja_boleta(boleta_id):
    """
    Dar de baja una boleta (soft delete)
    """
    try:
        boleta = Boleta.query.get(boleta_id)
        
        if not boleta:
            return jsonify({
                'success': False, 
                'message': 'Boleta no encontrada'
            }), 404
        
        # Dar de baja
        boleta.dar_de_baja()
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Boleta dada de baja correctamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de baja boleta: {str(e)}")
        return jsonify({
            'success': False, 
            'message': 'Error al dar de baja la boleta', 
            'error': str(e)
        }), 500


@boletas_bp.route('/boletas/<int:boleta_id>/alta', methods=['POST'])
def dar_alta_boleta(boleta_id):
    """
    Dar de alta una boleta (reactivar)
    """
    try:
        boleta = Boleta.query.get(boleta_id)
        
        if not boleta:
            return jsonify({
                'success': False, 
                'message': 'Boleta no encontrada'
            }), 404
        
        # Dar de alta
        boleta.dar_de_alta()
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Boleta dada de alta correctamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de alta boleta: {str(e)}")
        return jsonify({
            'success': False, 
            'message': 'Error al dar de alta la boleta', 
            'error': str(e)
        }), 500
        
@boletas_bp.route('/boletas/<int:boleta_id>', methods=['PUT'])
def update_boleta(boleta_id):
    """Actualizar información de una boleta"""
    try:
        from datetime import datetime
        
        boleta = Boleta.query.get_or_404(boleta_id)
        data = request.get_json()
        
        if 'nombre_boleta' in data:
            boleta.nombre_boleta = data['nombre_boleta']
        if 'tipo_documento' in data:
            boleta.tipo_documento = data['tipo_documento']
        if 'fecha_emision' in data:
            boleta.fecha_emision = datetime.strptime(data['fecha_emision'], '%Y-%m-%d').date()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Boleta actualizada',
            'boleta': boleta.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500