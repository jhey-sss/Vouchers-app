"""
API mejorada de búsqueda de boletas
Incluye filtros por tipo de RUC (RUC10/RUC20), estado activo, categoría de archivo
"""

from flask import Blueprint, request, jsonify
from app import db
from app.models import Boleta, ClientRUC, Archivo
from sqlalchemy import or_, and_
from datetime import datetime
import logging

search_bp = Blueprint('search', __name__)
logger = logging.getLogger(__name__)

# Configuración de tipos de RUC según SUNAT Perú
FILTROS_RUC = {
    'RUC10': {
        'nombre': 'RUC 10 (Persona Natural)',
        'documentos_habilitados': [
            {'codigo': 'RH', 'nombre': 'Recibo por Honorarios'},
            {'codigo': 'BV', 'nombre': 'Boleta de Venta'},
            {'codigo': 'FAC', 'nombre': 'Factura'},
            {'codigo': 'NC', 'nombre': 'Nota de Crédito'},
            {'codigo': 'ND', 'nombre': 'Nota de Débito'},
            {'codigo': 'GR', 'nombre': 'Guía de Remisión'}
        ]
    },
    'RUC20': {
        'nombre': 'RUC 20 (Persona Jurídica)',
        'documentos_habilitados': [
            {'codigo': 'FAC', 'nombre': 'Factura'},
            {'codigo': 'BV', 'nombre': 'Boleta de Venta'},
            {'codigo': 'NC', 'nombre': 'Nota de Crédito'},
            {'codigo': 'ND', 'nombre': 'Nota de Débito'},
            {'codigo': 'GR', 'nombre': 'Guía de Remisión'}
        ]
    }
}

@search_bp.route('/search', methods=['POST'])
def search_boletas():
    """
    Búsqueda avanzada de boletas con múltiples filtros
    
    Body JSON:
    {
        "ruc": "10123456789",               // RUC específico
        "tipo_ruc": "RUC10",                // RUC10 o RUC20
        "tipo_documento": "FAC",            // FAC, BV, RH, NC, ND, GR
        "categoria_archivo": "documento",   // documento, imagen, comprimido
        "tipo_archivo": ".pdf",             // .pdf, .xml, .cdr, etc
        "fecha_inicio": "2024-01-01",
        "fecha_fin": "2024-12-31",
        "nombre_archivo": "buscar",
        "activo": "true",                   // true, false, all
        "incluir_dados_baja": false,        // incluir registros dados de baja
        "page": 1,
        "per_page": 50
    }
    """
    try:
        data = request.get_json() or {}
        
        # Iniciar query con join a cliente
        query = db.session.query(Boleta).join(ClientRUC)
        
        # FILTRO 1: Estado activo/inactivo
        incluir_dados_baja = data.get('incluir_dados_baja', False)
        if not incluir_dados_baja:
            estado_activo = data.get('activo', 'true').lower()
            if estado_activo != 'all':
                activo = estado_activo == 'true'
                query = query.filter(Boleta.activo == activo)
                query = query.filter(ClientRUC.activo == activo)
        
        # FILTRO 2: Tipo de RUC (RUC10 o RUC20)
        tipo_ruc = data.get('tipo_ruc')
        if tipo_ruc and tipo_ruc in ['RUC10', 'RUC20']:
            query = query.filter(ClientRUC.tipo_ruc == tipo_ruc)
            logger.debug(f"Aplicando filtro tipo RUC: {tipo_ruc}")
        
        # FILTRO 3: RUC específico
        ruc = data.get('ruc')
        if ruc:
            query = query.filter(ClientRUC.ruc == ruc)
            logger.debug(f"Aplicando filtro RUC: {ruc}")
        
        # FILTRO 4: Tipo de documento
        tipo_documento = data.get('tipo_documento')
        if tipo_documento:
            query = query.filter(Boleta.tipo_documento == tipo_documento)
            logger.debug(f"Aplicando filtro tipo documento: {tipo_documento}")
        
        # FILTRO 5: Rango de fechas
        fecha_inicio = data.get('fecha_inicio')
        if fecha_inicio:
            try:
                fecha_inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
                query = query.filter(Boleta.fecha_emision >= fecha_inicio)
                logger.debug(f"Aplicando filtro fecha inicio: {fecha_inicio}")
            except ValueError:
                logger.warning(f"Formato de fecha_inicio inválido: {fecha_inicio}")
        
        fecha_fin = data.get('fecha_fin')
        if fecha_fin:
            try:
                fecha_fin = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
                query = query.filter(Boleta.fecha_emision <= fecha_fin)
                logger.debug(f"Aplicando filtro fecha fin: {fecha_fin}")
            except ValueError:
                logger.warning(f"Formato de fecha_fin inválido: {fecha_fin}")
        
        # FILTRO 6: Filtros de archivo (requiere join con Archivo)
        categoria_archivo = data.get('categoria_archivo')
        tipo_archivo = data.get('tipo_archivo')
        nombre_archivo = data.get('nombre_archivo')
        
        if categoria_archivo or tipo_archivo or nombre_archivo:
            query = query.join(Archivo)
            
            if categoria_archivo:
                query = query.filter(Archivo.categoria_archivo == categoria_archivo)
                logger.debug(f"Aplicando filtro categoría archivo: {categoria_archivo}")
            
            if tipo_archivo:
                query = query.filter(Archivo.tipo_archivo == tipo_archivo)
                logger.debug(f"Aplicando filtro tipo archivo: {tipo_archivo}")
            
            if nombre_archivo:
                query = query.filter(Archivo.nombre_archivo.contains(nombre_archivo))
                logger.debug(f"Aplicando filtro nombre archivo: {nombre_archivo}")
        
        # Ordenar por fecha de emisión descendente
        query = query.order_by(Boleta.fecha_emision.desc())
        
        # Paginación
        page = data.get('page', 1)
        per_page = data.get('per_page', 50)
        
        # Limitar per_page a un máximo razonable
        per_page = min(per_page, 100)
        
        # Ejecutar query con paginación
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        # Preparar respuesta
        results = {
            'success': True,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev,
            'boletas': [boleta.to_dict() for boleta in pagination.items]
        }
        
        logger.info(f"Búsqueda completada: {pagination.total} resultados encontrados")
        
        return jsonify(results), 200
        
    except Exception as e:
        logger.error(f"Error en búsqueda: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al realizar la búsqueda',
            'details': str(e)
        }), 500

@search_bp.route('/search/filtros', methods=['GET'])
def get_filtros_disponibles():
    """
    Obtener lista de filtros disponibles para búsqueda
    """
    try:
        # Obtener tipos de RUC únicos
        tipos_ruc = db.session.query(ClientRUC.tipo_ruc).distinct().all()
        tipos_ruc_list = [tipo[0] for tipo in tipos_ruc if tipo[0]]
        
        # Obtener tipos de documento únicos
        tipos_documento = db.session.query(Boleta.tipo_documento).distinct().all()
        tipos_documento_list = [tipo[0] for tipo in tipos_documento if tipo[0]]
        
        # Obtener categorías de archivo
        categorias = db.session.query(Archivo.categoria_archivo).distinct().all()
        categorias_list = [cat[0] for cat in categorias if cat[0]]
        
        # Obtener tipos de archivo
        tipos_archivo = db.session.query(Archivo.tipo_archivo).distinct().all()
        tipos_archivo_list = [tipo[0] for tipo in tipos_archivo if tipo[0]]
        
        return jsonify({
            'success': True,
            'filtros': {
                'tipos_ruc': [
                    {
                        'codigo': tipo_ruc,
                        'nombre': FILTROS_RUC.get(tipo_ruc, {}).get('nombre', tipo_ruc),
                        'documentos_habilitados': FILTROS_RUC.get(tipo_ruc, {}).get('documentos_habilitados', [])
                    }
                    for tipo_ruc in tipos_ruc_list
                ],
                'tipos_documento': tipos_documento_list,
                'categorias_archivo': categorias_list,
                'tipos_archivo': tipos_archivo_list,
                'estados': [
                    {'codigo': 'true', 'nombre': 'Activos'},
                    {'codigo': 'false', 'nombre': 'Dados de baja'},
                    {'codigo': 'all', 'nombre': 'Todos'}
                ]
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo filtros: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al obtener filtros disponibles'
        }), 500

@search_bp.route('/search/ruc/info', methods=['GET'])
def get_ruc_info():
    """
    Obtener información sobre los tipos de RUC y documentos habilitados
    """
    return jsonify({
        'success': True,
        'info_ruc': FILTROS_RUC
    }), 200

@search_bp.route('/search/stats', methods=['GET'])
def get_search_stats():
    """
    Obtener estadísticas generales del sistema
    """
    try:
        # Solo mostrar estadísticas de registros activos
        total_clientes = ClientRUC.query.filter_by(activo=True).count()
        total_boletas = Boleta.query.filter_by(activo=True).count()
        total_archivos = Archivo.query.filter_by(activo=True).count()
        
        # Estadísticas por tipo de RUC
        clientes_ruc10 = ClientRUC.query.filter_by(tipo_ruc='RUC10', activo=True).count()
        clientes_ruc20 = ClientRUC.query.filter_by(tipo_ruc='RUC20', activo=True).count()
        
        # Estadísticas por categoría de archivo
        docs = Archivo.query.filter_by(categoria_archivo=Archivo.CATEGORIA_DOCUMENTO, activo=True).count()
        imgs = Archivo.query.filter_by(categoria_archivo=Archivo.CATEGORIA_IMAGEN, activo=True).count()
        comp = Archivo.query.filter_by(categoria_archivo=Archivo.CATEGORIA_COMPRIMIDO, activo=True).count()
        
        return jsonify({
            'success': True,
            'stats': {
                'totales': {
                    'clientes': total_clientes,
                    'boletas': total_boletas,
                    'archivos': total_archivos
                },
                'por_tipo_ruc': {
                    'RUC10': clientes_ruc10,
                    'RUC20': clientes_ruc20
                },
                'por_categoria_archivo': {
                    'documentos': docs,
                    'imagenes': imgs,
                    'comprimidos': comp
                }
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error obteniendo estadísticas: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Error al obtener estadísticas'
        }), 500
