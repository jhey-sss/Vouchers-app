from flask import Blueprint, jsonify, current_app
from app import db
from app.models import ClientRUC, Boleta, Archivo
from datetime import datetime
import os
import logging

utils_bp = Blueprint('utils', __name__)
logger = logging.getLogger(__name__)

@utils_bp.route('/stats', methods=['GET'])
def get_statistics():
    """
    Endpoint para obtener estadísticas del sistema
    """
    try:
        # Contar registros en las tablas principales
        stats = {
            'total_clientes': ClientRUC.query.count(),
            'total_boletas': Boleta.query.count(),
            'total_archivos': Archivo.query.count()
        }
        
        # Estadísticas por tipo de archivo
        tipos_query = db.session.query(
            Archivo.tipo_archivo,
            db.func.count(Archivo.id)
        ).group_by(Archivo.tipo_archivo).all()
        
        stats['archivos_por_tipo'] = {tipo: count for tipo, count in tipos_query}
        
        # Boletas por mes (últimos 12 meses)
        meses_query = db.session.query(
            db.func.date_format(Boleta.fecha_emision, '%Y-%m').label('mes'),
            db.func.count(Boleta.id).label('total')
        ).group_by('mes').order_by(db.desc('mes')).limit(12).all()
        
        stats['boletas_por_mes'] = {mes: total for mes, total in meses_query}
        
        return jsonify(stats), 200
        
    except Exception as e:
        logger.error(f"Error en get_statistics: {str(e)}", exc_info=True)
        return jsonify({
            'error': 'Error interno del servidor'
        }), 500

@utils_bp.route('/stats/today', methods=['GET'])
def get_today_stats():
    """
    Endpoint para obtener estadísticas del día actual
    """
    try:
        today = datetime.now().date()
        
        # Archivos subidos hoy (usando fecha_subida)
        uploads_today = Archivo.query.filter(
            db.func.date(Archivo.fecha_subida) == today
        ).count()
        
        # Boletas con fecha de emisión de hoy
        boletas_today = Boleta.query.filter(
            db.func.date(Boleta.fecha_emision) == today
        ).count()
        
        return jsonify({
            'uploads': uploads_today,
            'files': boletas_today
        }), 200
        
    except Exception as e:
        logger.error(f"Error en get_today_stats: {str(e)}", exc_info=True)
        # Fallback seguro
        return jsonify({
            'uploads': 0,
            'files': 0,
            'note': 'Estadísticas temporales'
        }), 200

@utils_bp.route('/health', methods=['GET'])
def health_check():
    """
    Endpoint para verificar el estado de la aplicación
    """
    try:
        # Verificar conexión a base de datos
        db.session.execute(db.text('SELECT 1'))
        database_status = 'connected'
        
        # Verificar acceso al sistema de archivos
        base_path = current_app.config.get('BASE_STORAGE_PATH', './storage')
        temp_path = current_app.config.get('TEMP_UPLOAD_PATH', './temp')
        
        storage_accessible = os.path.exists(base_path) and os.access(base_path, os.W_OK)
        temp_accessible = os.path.exists(temp_path) and os.access(temp_path, os.W_OK)
        
        # Determinar estado general
        if database_status == 'connected' and storage_accessible and temp_accessible:
            overall_status = 'healthy'
        else:
            overall_status = 'degraded'
        
        return jsonify({
            'status': overall_status,
            'timestamp': datetime.utcnow().isoformat(),
            'database': 'mysql',
            'components': {
                'database': database_status,
                'storage': {
                    'path': base_path,
                    'accessible': storage_accessible
                },
                'temp_storage': {
                    'path': temp_path,
                    'accessible': temp_accessible
                }
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Error en health_check: {str(e)}", exc_info=True)
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500
        
        
        
