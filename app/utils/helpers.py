"""
Funciones auxiliares para la aplicación
"""

import re
from datetime import datetime, date
from typing import Optional

def validate_ruc(ruc: str) -> bool:
    """
    Valida que un RUC tenga el formato correcto (11 dígitos)
    
    Parámetros:
    - ruc: Cadena con el RUC a validar
    
    Retorna:
    - True si es válido, False si no
    """
    if not ruc:
        return False
    
    # Eliminar espacios y verificar que sean solo dígitos
    ruc_clean = ruc.strip()
    
    # Debe tener exactamente 11 dígitos
    if not ruc_clean.isdigit() or len(ruc_clean) != 11:
        return False
    
    return True

def format_file_size(size_bytes: int) -> str:
    """
    Convierte bytes a formato legible (KB, MB, GB)
    
    Parámetros:
    - size_bytes: Tamaño en bytes
    
    Retorna:
    - Cadena formateada (ej: "1.5 MB")
    """
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    
    while size >= 1024.0 and i < len(size_names) - 1:
        size /= 1024.0
        i += 1
    
    return f"{size:.1f} {size_names[i]}"

def safe_filename(filename: str) -> str:
    """
    Limpia un nombre de archivo para que sea seguro usar en el sistema
    
    Parámetros:
    - filename: Nombre original del archivo
    
    Retorna:
    - Nombre de archivo limpio
    """
    if not filename:
        return "archivo_sin_nombre"
    
    # Eliminar caracteres peligrosos
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
    
    # Eliminar múltiples espacios y guiones bajos
    safe_name = re.sub(r'[_\s]+', '_', safe_name)
    
    # Eliminar guiones bajos al inicio y final
    safe_name = safe_name.strip('_')
    
    return safe_name or "archivo_sin_nombre"

def parse_date_flexible(date_str: str) -> Optional[date]:
    """
    Parsea fechas en múltiples formatos comunes
    
    Parámetros:
    - date_str: Cadena con la fecha
    
    Retorna:
    - Objeto date si puede parsearlo, None si no
    """
    if not date_str:
        return None
    
    # Formatos a probar
    formats = [
        '%Y-%m-%d',      # 2024-02-15
        '%d/%m/%Y',      # 15/02/2024
        '%d-%m-%Y',      # 15-02-2024
        '%Y/%m/%d',      # 2024/02/15
        '%d.%m.%Y',      # 15.02.2024
        '%Y.%m.%d'       # 2024.02.15
    ]
    
    date_clean = date_str.strip()
    
    for fmt in formats:
        try:
            return datetime.strptime(date_clean, fmt).date()
        except ValueError:
            continue
    
    return None

def extract_ruc_from_text(text: str) -> Optional[str]:
    """
    Busca y extrae un RUC de un texto libre
    
    Parámetros:
    - text: Texto donde buscar
    
    Retorna:
    - RUC si lo encuentra, None si no
    """
    if not text:
        return None
    
    # Patrones comunes para RUC en documentos
    patterns = [
        r'RUC[:\s]*(\d{11})',           # RUC: 12345678901
        r'R\.U\.C[:\s]*(\d{11})',       # R.U.C: 12345678901
        r'(?:^|\s)(\d{11})(?:\s|$)',    # 11 dígitos solos
    ]
    
    text_upper = text.upper()
    
    for pattern in patterns:
        match = re.search(pattern, text_upper)
        if match:
            ruc = match.group(1)
            if validate_ruc(ruc):
                return ruc
    
    return None