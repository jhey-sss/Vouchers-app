"""
Utilidades para manejo de fechas y zonas horarias
Configura la zona horaria de Perú para toda la aplicación
"""

from datetime import datetime, timezone, timedelta
import pytz

# Zona horaria de Perú (UTC-5)
PERU_TZ = pytz.timezone('America/Lima')

def get_peru_now():
    """
    Obtiene la fecha y hora actual en la zona horaria de Perú
    
    Returns:
        datetime: Fecha y hora actual en Perú (zona horaria UTC-5)
    """
    return datetime.now(PERU_TZ)

def get_peru_today():
    """
    Obtiene la fecha actual en la zona horaria de Perú
    
    Returns:
        date: Fecha actual en Perú
    """
    return get_peru_now().date()

def convert_to_peru_tz(dt):
    """
    Convierte una fecha/hora a la zona horaria de Perú
    
    Args:
        dt: datetime object (aware o naive)
        
    Returns:
        datetime: datetime en zona horaria de Perú
    """
    if dt is None:
        return None
    
    # Si es naive, asumimos que es UTC
    if dt.tzinfo is None:
        dt = pytz.utc.localize(dt)
    
    # Convertir a zona horaria de Perú
    return dt.astimezone(PERU_TZ)

def localize_to_peru(dt):
    """
    Localiza una fecha naive a la zona horaria de Perú
    
    Args:
        dt: datetime naive (sin zona horaria)
        
    Returns:
        datetime: datetime con zona horaria de Perú
    """
    if dt is None:
        return None
    
    # Si ya tiene timezone, convertir
    if dt.tzinfo is not None:
        return dt.astimezone(PERU_TZ)
    
    # Si es naive, localizar directamente a Perú
    return PERU_TZ.localize(dt)

def format_peru_datetime(dt, format_str='%Y-%m-%d %H:%M:%S'):
    """
    Formatea una fecha en zona horaria de Perú
    
    Args:
        dt: datetime object
        format_str: formato de salida
        
    Returns:
        str: fecha formateada
    """
    if dt is None:
        return None
    
    peru_dt = convert_to_peru_tz(dt)
    return peru_dt.strftime(format_str)

def get_system_timezone_offset():
    """
    Obtiene el offset de la zona horaria del sistema
    
    Returns:
        str: Offset en formato +/-HH:MM
    """
    now = get_peru_now()
    offset = now.utcoffset()
    
    if offset is None:
        return '+00:00'
    
    total_seconds = int(offset.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    
    sign = '+' if hours >= 0 else '-'
    return f'{sign}{abs(hours):02d}:{abs(minutes):02d}'
