"""
API CRUD para gestión de usuarios RUC (clientes)
Incluye endpoints para crear, editar, eliminar, dar de baja/alta
Soporta búsqueda tanto por ID como por RUC
"""

from flask import Blueprint, request, jsonify
from app import db
from app.models import ClientRUC, Boleta
from app.utils.timezone_utils import get_peru_now
import logging

client_ruc_bp = Blueprint('client_ruc', __name__)
logger = logging.getLogger(__name__)

@client_ruc_bp.route('/clientes', methods=['GET'])
def get_clientes():
    """
    Obtener lista de clientes RUC con filtros opcionales
    
    Query params:
    - activo: filtrar por estado (true/false/all)
    - tipo_ruc: filtrar por tipo de RUC (RUC10/RUC20)
    - ruc: buscar por RUC específico
    """
    try:
        query = ClientRUC.query
        
        # Filtro por estado activo
        estado_activo = request.args.get('activo', 'true').lower()
        if estado_activo != 'all':
            activo = estado_activo == 'true'
            query = query.filter_by(activo=activo)
        
        # Filtro por tipo de RUC
        tipo_ruc = request.args.get('tipo_ruc')
        if tipo_ruc and tipo_ruc in ['RUC10', 'RUC20']:
            query = query.filter_by(tipo_ruc=tipo_ruc)
        
        # Filtro por RUC específico
        ruc = request.args.get('ruc')
        if ruc:
            query = query.filter_by(ruc=ruc)
        
        clientes = query.order_by(ClientRUC.fecha_creacion.desc()).all()
        
        return jsonify({
            'success': True,
            'total': len(clientes),
            'clientes': [cliente.to_dict() for cliente in clientes]
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo clientes: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al obtener clientes'
        }), 500

@client_ruc_bp.route('/clientes/<int:cliente_id>', methods=['GET'])
def get_cliente_by_id(cliente_id):
    """Obtener información de un cliente específico por ID"""
    try:
        cliente = ClientRUC.query.get_or_404(cliente_id)
        return jsonify({
            'success': True,
            'cliente': cliente.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo cliente {cliente_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Cliente no encontrado'
        }), 404

@client_ruc_bp.route('/clientes/ruc/<string:ruc>', methods=['GET'])
def get_cliente_by_ruc(ruc):
    """Obtener información de un cliente específico por RUC"""
    try:
        cliente = ClientRUC.query.filter_by(ruc=ruc).first_or_404()
        return jsonify({
            'success': True,
            'cliente': cliente.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo cliente RUC {ruc}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Cliente no encontrado'
        }), 404

@client_ruc_bp.route('/clientes', methods=['POST'])
def create_cliente():
    """
    Crear un nuevo cliente RUC
    
    Body JSON:
    {
        "ruc": "10123456789",
        "razon_social": "Nombre del cliente"
    }
    """
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        if not data or not data.get('ruc') or not data.get('razon_social'):
            return jsonify({
                'success': False,
                'error': 'RUC y razón social son requeridos'
            }), 400
        
        ruc = data['ruc'].strip()
        razon_social = data['razon_social'].strip()
        
        # Validar RUC
        if len(ruc) != 11 or not ruc.isdigit():
            return jsonify({
                'success': False,
                'error': 'RUC debe tener 11 dígitos numéricos'
            }), 400
        
        if not (ruc.startswith('10') or ruc.startswith('20')):
            return jsonify({
                'success': False,
                'error': 'RUC debe iniciar con 10 o 20'
            }), 400
        
        # Verificar si ya existe
        cliente_existente = ClientRUC.query.filter_by(ruc=ruc).first()
        if cliente_existente:
            return jsonify({
                'success': False,
                'error': f'Ya existe un cliente con RUC {ruc}'
            }), 409
        
        # Crear nuevo cliente
        nuevo_cliente = ClientRUC(
            ruc=ruc,
            razon_social=razon_social
        )
        
        db.session.add(nuevo_cliente)
        db.session.commit()
        
        logger.info(f"Cliente creado: {ruc} - {razon_social}")
        
        return jsonify({
            'success': True,
            'message': 'Cliente creado exitosamente',
            'cliente': nuevo_cliente.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creando cliente: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al crear cliente'
        }), 500

@client_ruc_bp.route('/clientes/<int:cliente_id>', methods=['PUT'])
def update_cliente_by_id(cliente_id):
    """
    Actualizar información de un cliente por ID
    
    Body JSON:
    {
        "razon_social": "Nuevo nombre",
        "tipo_ruc": "RUC10"
    }
    """
    try:
        cliente = ClientRUC.query.get_or_404(cliente_id)
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No se enviaron datos para actualizar'
            }), 400
        
        # Actualizar razón social si se proporciona
        if 'razon_social' in data:
            nueva_razon = data['razon_social'].strip()
            if nueva_razon:
                cliente.razon_social = nueva_razon
        
        # Actualizar tipo de RUC si se proporciona
        if 'tipo_ruc' in data and data['tipo_ruc'] in ['RUC10', 'RUC20']:
            cliente.tipo_ruc = data['tipo_ruc']
        
        db.session.commit()
        
        logger.info(f"Cliente {cliente_id} actualizado")
        
        return jsonify({
            'success': True,
            'message': 'Cliente actualizado exitosamente',
            'cliente': cliente.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error actualizando cliente {cliente_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al actualizar cliente'
        }), 500

@client_ruc_bp.route('/clientes/ruc/<string:ruc>', methods=['PUT'])
def update_cliente_by_ruc(ruc):
    """
    Actualizar información de un cliente por RUC
    
    Body JSON:
    {
        "razon_social": "Nuevo nombre",
        "tipo_ruc": "RUC10"
    }
    """
    try:
        cliente = ClientRUC.query.filter_by(ruc=ruc).first_or_404()
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No se enviaron datos para actualizar'
            }), 400
        
        # Actualizar razón social si se proporciona
        if 'razon_social' in data:
            nueva_razon = data['razon_social'].strip()
            if nueva_razon:
                cliente.razon_social = nueva_razon
        
        # Actualizar tipo de RUC si se proporciona
        if 'tipo_ruc' in data and data['tipo_ruc'] in ['RUC10', 'RUC20']:
            cliente.tipo_ruc = data['tipo_ruc']
        
        db.session.commit()
        
        logger.info(f"Cliente RUC {ruc} actualizado")
        
        return jsonify({
            'success': True,
            'message': 'Cliente actualizado exitosamente',
            'cliente': cliente.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error actualizando cliente RUC {ruc}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al actualizar cliente'
        }), 500

@client_ruc_bp.route('/clientes/<int:cliente_id>', methods=['DELETE'])
def delete_cliente(cliente_id):
    """Eliminar permanentemente un cliente (CUIDADO: Elimina también sus boletas y archivos)"""
    try:
        cliente = ClientRUC.query.get_or_404(cliente_id)
        
        # Verificar si tiene boletas asociadas
        num_boletas = Boleta.query.filter_by(cliente_ruc_id=cliente_id).count()
        
        if num_boletas > 0:
            return jsonify({
                'success': False,
                'error': f'No se puede eliminar. El cliente tiene {num_boletas} boletas asociadas. '
                        'Considere dar de baja en lugar de eliminar.'
            }), 409
        
        db.session.delete(cliente)
        db.session.commit()
        
        logger.info(f"Cliente {cliente_id} eliminado permanentemente")
        
        return jsonify({
            'success': True,
            'message': 'Cliente eliminado exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error eliminando cliente {cliente_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al eliminar cliente'
        }), 500

@client_ruc_bp.route('/clientes/<int:cliente_id>/baja', methods=['POST', 'PUT'])
def dar_baja_cliente_by_id(cliente_id):
    """Dar de baja un cliente por ID (inactivarlo sin eliminarlo)"""
    try:
        cliente = ClientRUC.query.get_or_404(cliente_id)
        
        if not cliente.activo:
            return jsonify({
                'success': False,
                'error': 'El cliente ya está dado de baja'
            }), 400
        
        cliente.dar_de_baja()
        
        # También dar de baja todas las boletas del cliente
        for boleta in cliente.boletas:
            boleta.dar_de_baja()
        
        db.session.commit()
        
        logger.info(f"Cliente {cliente_id} dado de baja")
        
        return jsonify({
            'success': True,
            'message': 'Cliente dado de baja exitosamente',
            'cliente': cliente.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de baja cliente {cliente_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de baja cliente'
        }), 500

@client_ruc_bp.route('/clientes/ruc/<string:ruc>/baja', methods=['POST', 'PUT'])
def dar_baja_cliente_by_ruc(ruc):
    """Dar de baja un cliente por RUC (inactivarlo sin eliminarlo)"""
    try:
        cliente = ClientRUC.query.filter_by(ruc=ruc).first_or_404()
        
        if not cliente.activo:
            return jsonify({
                'success': False,
                'error': 'El cliente ya está dado de baja'
            }), 400
        
        cliente.dar_de_baja()
        
        # También dar de baja todas las boletas del cliente
        for boleta in cliente.boletas:
            boleta.dar_de_baja()
        
        db.session.commit()
        
        logger.info(f"Cliente RUC {ruc} dado de baja")
        
        return jsonify({
            'success': True,
            'message': f'Cliente {ruc} dado de baja exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de baja cliente RUC {ruc}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de baja cliente'
        }), 500

@client_ruc_bp.route('/clientes/<int:cliente_id>/alta', methods=['POST', 'PUT'])
def dar_alta_cliente_by_id(cliente_id):
    """Dar de alta un cliente por ID (reactivarlo)"""
    try:
        cliente = ClientRUC.query.get_or_404(cliente_id)
        
        if cliente.activo:
            return jsonify({
                'success': False,
                'error': 'El cliente ya está activo'
            }), 400
        
        cliente.dar_de_alta()
        db.session.commit()
        
        logger.info(f"Cliente {cliente_id} dado de alta")
        
        return jsonify({
            'success': True,
            'message': 'Cliente dado de alta exitosamente',
            'cliente': cliente.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de alta cliente {cliente_id}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de alta cliente'
        }), 500

@client_ruc_bp.route('/clientes/ruc/<string:ruc>/alta', methods=['POST', 'PUT'])
def dar_alta_cliente_by_ruc(ruc):
    """Dar de alta un cliente por RUC (reactivarlo)"""
    try:
        cliente = ClientRUC.query.filter_by(ruc=ruc).first_or_404()
        
        if cliente.activo:
            return jsonify({
                'success': False,
                'error': 'El cliente ya está activo'
            }), 400
        
        cliente.dar_de_alta()
        db.session.commit()
        
        logger.info(f"Cliente RUC {ruc} dado de alta")
        
        return jsonify({
            'success': True,
            'message': f'Cliente {ruc} dado de alta exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error dando de alta cliente RUC {ruc}: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al dar de alta cliente'
        }), 500