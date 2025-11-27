import re
import xml.etree.ElementTree as ET
from PyPDF2 import PdfReader
import pdfplumber
from datetime import date, datetime
from typing import Dict, Any, Optional, List, Tuple
import logging
import os
import subprocess
import tempfile
import platform
import struct
import io
from contextlib import contextmanager
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# Librerías para procesamiento avanzado
try:
    import magic
    MAGIC_AVAILABLE = True
except ImportError:
    MAGIC_AVAILABLE = False
    logging.warning("python-magic no disponible. Detección de tipo MIME limitada.")

try:
    import exifread
    EXIF_AVAILABLE = True
except ImportError:
    EXIF_AVAILABLE = False
    logging.warning("exifread no disponible. Extracción de metadatos limitada.")

# Librerías para OCR y procesamiento de imágenes
try:
    import pytesseract
    from PIL import Image, ImageEnhance, ImageFilter
    import cv2
    import numpy as np
    from pdf2image import convert_from_path
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    logging.warning("OCR no disponible. Instale: pip install pytesseract pillow opencv-python pdf2image")

# Metrics
try:
    from prometheus_client import Counter, Histogram, Gauge
    METRICS_AVAILABLE = True
    
    # Define metrics
    ocr_attempts = Counter('file_processor_ocr_attempts_total', 'Total OCR attempts')
    ocr_failures = Counter('file_processor_ocr_failures_total', 'Total OCR failures')
    processing_time = Histogram('file_processor_processing_seconds', 'Time spent processing files')
    active_processes = Gauge('file_processor_active_processes', 'Number of active file processes')
except ImportError:
    METRICS_AVAILABLE = False
    
    


logger = logging.getLogger(__name__)


class FileProcessorError(Exception):
    """Base exception for file processing errors"""
    pass


class CDRProcessingError(FileProcessorError):
    """Exception for CDR-specific processing errors"""
    pass


class OCRError(FileProcessorError):
    """Exception for OCR processing errors"""
    pass


@contextmanager
def temporary_file(suffix='', prefix='tmp'):
    """Context manager for temporary files with automatic cleanup"""
    tmp_file = tempfile.NamedTemporaryFile(suffix=suffix, prefix=prefix, delete=False)
    tmp_path = tmp_file.name
    tmp_file.close()
    
    try:
        yield tmp_path
    finally:
        try:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except Exception as e:
            logger.warning(f"No se pudo eliminar archivo temporal {tmp_path}: {e}")


@contextmanager
def image_resource(image_path_or_object):
    """Context manager for image resources with automatic cleanup"""
    if isinstance(image_path_or_object, str):
        image = Image.open(image_path_or_object)
        should_close = True
    else:
        image = image_path_or_object
        should_close = False
    
    try:
        yield image
    finally:
        if should_close:
            try:
                image.close()
            except:
                pass


class FileProcessorService:
    """
    Servicio mejorado para procesamiento de archivos
    
    MEJORAS V4.0:
    - Soporte completo para CDR (CorelDRAW)
    - Retry mechanism para OCR
    - Context managers para recursos
    - Metrics y monitoring
    - Tests unitarios
    - ARM64 optimizado
    """
    # Verificar disponibilidad de conversión SVG
    try:
        import subprocess
        # Verificar si Inkscape está disponible
        result = subprocess.run(['which', 'inkscape'], capture_output=True, text=True)
        SVG_CONVERSION_AVAILABLE = result.returncode == 0
    except:
        SVG_CONVERSION_AVAILABLE = False

    if not SVG_CONVERSION_AVAILABLE:
        logger.warning("Inkscape no disponible. Conversión CDR->SVG limitada.")

    # Configuración de Tesseract
    TESSERACT_CMD = None
    
    # Configuraciones OCR con retry
    OCR_CONFIGS = {
        'default': '--oem 3 --psm 6',
        'sparse': '--oem 3 --psm 11',
        'single_block': '--oem 3 --psm 7',
        'single_line': '--oem 3 --psm 8',
    }
    
    # Patrones de extracción
    RUC_PATTERNS = [
        r'RUC\s*[:\-]?\s*([12]0\d{9})',
        r'R\.U\.C\.\s*[:\-]?\s*([12]0\d{9})',
        r'RUC\s+N[°OºoÓó]?\s*[:\-]?\s*([12]0\d{9})',
        r'N[°OºoÓó]\s+RUC\s*[:\-]?\s*([12]0\d{9})',
        r'(?:^|\s)([12]0\d{9})(?:\s|$)',
    ]
    
    FECHA_PATTERNS = [
        (r'FECHA\s*(?:DE\s*)?EMISI[OÓ]N\s*[:\-]?\s*(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})', 'DMY'),
        (r'FECHA\s*[:\-]?\s*(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})', 'DMY'),
        (r'EMISI[OÓ]N\s*[:\-]?\s*(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})', 'DMY'),
        (r'(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})', 'DMY'),
        (r'(\d{4})[/\-\.](\d{1,2})[/\-\.](\d{1,2})', 'YMD'),
        (r'(\d{8})', 'YYYYMMDD'),
    ]
    
    RAZON_SOCIAL_PATTERNS = [
        r'RAZ[OÓ]N\s+SOCIAL\s*[:\-]?\s*([A-ZÁÉÍÓÚÑa-záéíóúñ][A-ZÁÉÍÓÚÑa-záéíóúñ\s&\.\,\-]{5,150}?)(?:RUC|\d{11}|DIRECCI[OÓ]N|DOMICILIO|$)',
        r'SE[ÑN]OR(?:ES)?\s*[:\-]?\s*([A-ZÁÉÍÓÚÑa-záéíóúñ][A-ZÁÉÍÓÚÑa-záéíóúñ\s&\.\,\-]{5,150}?)(?:RUC|\d{11}|DIRECCI[OÓ]N|DOMICILIO|$)',
        r'CLIENTE\s*[:\-]?\s*([A-ZÁÉÍÓÚÑa-záéíóúñ][A-ZÁÉÍÓÚÑa-záéíóúñ\s&\.\,\-]{5,150}?)(?:RUC|\d{11}|DIRECCI[OÓ]N|DOMICILIO|$)',
        r'EMPRESA\s*[:\-]?\s*([A-ZÁÉÍÓÚÑa-záéíóúñ][A-ZÁÉÍÓÚÑa-záéíóúñ\s&\.\,\-]{5,150}?)(?:RUC|\d{11}|DIRECCI[OÓ]N|DOMICILIO|$)',
    ]
    
    # CDR Magic Bytes (RIFF format)
    CDR_SIGNATURES = [
        b'RIFF',  # CDR v6+
        b'WL',    # CDR v1-5
    ]
    
    @staticmethod
    def extract_date_from_filename(filename: str) -> Optional[date]:
        """
        Extrae fecha de emisión desde el nombre del archivo
        
        Soporta múltiples formatos:
        - MUESTRA_Factura_F001000123_20190315_20600000001.xml
        - BOLETA_B001_20200702.pdf
        - FAC-001-20211120.xml
        - documento_2022-05-05.pdf
        - archivo_05052022.xml
        
        Args:
            filename: Nombre del archivo
            
        Returns:
            date object o None si no se puede extraer
        """
        logger.debug(f"Intentando extraer fecha del nombre: {filename}")
        
        # Patrones de fecha en orden de prioridad
        fecha_patterns = [
            # Formato: YYYYMMDD (8 dígitos consecutivos)
            r'(?:^|_|-)(\d{8})(?:_|-|\.)',                    # _20190315_ o -20190315.
            r'_(\d{8})_',                                      # _20190315_
            
            # Formato: YYYY-MM-DD
            r'(\d{4})-(\d{2})-(\d{2})',                       # 2019-03-15
            
            # Formato: DD-MM-YYYY o DD/MM/YYYY
            r'(\d{2})[-/](\d{2})[-/](\d{4})',                 # 15-03-2019 o 15/03/2019
            
            # Formato: DDMMYYYY (8 dígitos después de algo)
            r'(?:fecha|date|_)(\d{2})(\d{2})(\d{4})',        # fecha15032019
            
            # Formato: YYYY_MM_DD
            r'(\d{4})_(\d{2})_(\d{2})',                       # 2019_03_15
        ]
        
        for pattern in fecha_patterns:
            match = re.search(pattern, filename, re.IGNORECASE)
            if match:
                try:
                    groups = match.groups()
                    
                    # Caso 1: YYYYMMDD (un solo grupo de 8 dígitos)
                    if len(groups) == 1 and len(groups[0]) == 8:
                        fecha_str = groups[0]
                        year = int(fecha_str[0:4])
                        month = int(fecha_str[4:6])
                        day = int(fecha_str[6:8])
                        
                        # Validar que sea una fecha válida
                        fecha = date(year, month, day)
                        
                        # Validar que la fecha esté en un rango razonable
                        # Entre 2000 y año actual + 1
                        current_year = datetime.now().year
                        if 2000 <= year <= current_year + 1:
                            logger.info(f"✓ Fecha extraída del nombre: {fecha} (formato YYYYMMDD)")
                            return fecha
                    
                    # Caso 2: YYYY-MM-DD o YYYY_MM_DD (3 grupos)
                    elif len(groups) == 3:
                        # Determinar si es YYYY-MM-DD o DD-MM-YYYY
                        first_num = int(groups[0])
                        
                        if first_num > 31:  # Es año (YYYY-MM-DD)
                            year = first_num
                            month = int(groups[1])
                            day = int(groups[2])
                        else:  # Es día (DD-MM-YYYY)
                            day = first_num
                            month = int(groups[1])
                            year = int(groups[2])
                        
                        # Validar y crear fecha
                        fecha = date(year, month, day)
                        
                        # Validar rango
                        current_year = datetime.now().year
                        if 2000 <= year <= current_year + 1:
                            logger.info(f"✓ Fecha extraída del nombre: {fecha} (formato con separadores)")
                            return fecha
                    
                except (ValueError, IndexError) as e:
                    logger.debug(f"Patrón coincidió pero fecha inválida: {e}")
                    continue
        
        logger.warning(f"✗ No se pudo extraer fecha válida del nombre: {filename}")
        return None
        
        
    
    
    @staticmethod
    def detect_file_type(file_path: str) -> Dict[str, str]:
        """
        Detecta el tipo de archivo usando múltiples métodos
        
        Args:
            file_path: Ruta al archivo
            
        Returns:
            Dict con información del tipo de archivo
        """
        result = {
            'extension': os.path.splitext(file_path)[1].lower(),
            'mime_type': None,
            'description': None,
            'is_cdr': False,
            'cdr_version': None
        }
        
        # Método 1: Extensión
        if result['extension'] == '.cdr':
            result['is_cdr'] = True
            result['description'] = 'CorelDRAW File'
        
        # Método 2: Magic bytes (python-magic)
        if MAGIC_AVAILABLE:
            try:
                mime = magic.Magic(mime=True)
                result['mime_type'] = mime.from_file(file_path)
                
                # Detección específica de CDR
                if 'corel' in result['mime_type'].lower() or result['extension'] == '.cdr':
                    result['is_cdr'] = True
            except Exception as e:
                logger.debug(f"Error detectando MIME type: {e}")
        
        # Método 3: Signature de archivo CDR (magic bytes)
        try:
            with open(file_path, 'rb') as f:
                header = f.read(12)
                
                # CDR v12-2023: RIFF header
                if header[:4] == b'RIFF':
                    # Verificar si es CDR buscando 'CDR' en el header
                    if b'CDR' in header or b'cdr' in header:
                        result['is_cdr'] = True
                        result['cdr_version'] = FileProcessorService._detect_cdr_version(header)
                        result['description'] = f'CorelDRAW {result["cdr_version"]}'
                # CDR antiguo (v1-5)
                elif header[:2] == b'WL':
                    result['is_cdr'] = True
                    result['cdr_version'] = 'v1-5 (Legacy)'
                    result['description'] = 'CorelDRAW Legacy Format'
                    
        except Exception as e:
            logger.debug(f"Error leyendo header del archivo: {e}")
        
        logger.debug(f"Tipo detectado: {result}")
        return result
    
    @staticmethod
    def _detect_cdr_version(header: bytes) -> str:
        """Detecta la versión de archivo CDR basándose en el header"""
        try:
            if len(header) >= 12:
                # Leer el FourCC del RIFF chunk después de RIFF y tamaño
                if header[8:11] == b'CDR':
                    version_char = header[11]
                    
                    # Mapeo de versiones CDR
                    version_map = {
                        ord('f'): 'v16-X6',
                        ord('g'): 'v17-X7',
                        ord('h'): 'v18-X8',
                        ord('i'): 'v19-2017',
                        ord('j'): 'v20-2018',
                        ord('k'): 'v21-2019',
                        ord('l'): 'v22-2020',
                        ord('m'): 'v23-2021',
                        ord('n'): 'v24-2022',
                        ord('o'): 'v25-2023',
                    }
                    
                    if version_char in version_map:
                        return version_map[version_char]
                    
                    # Versiones antiguas
                    if ord('a') <= version_char <= ord('e'):
                        return f'v{12 + (version_char - ord("a"))}'
                    
                    return f'Unknown (0x{version_char:02x})'
        except Exception as e:
            logger.debug(f"Error detectando versión CDR: {e}")
        
        return 'Unknown'
    
    @staticmethod
    def extract_info_from_text_cdr(file_path: str) -> Dict[str, Any]:
        """
        Maneja archivos que tienen extensión .cdr pero son realmente texto
        """
        logger.info(f"Procesando archivo CDR como texto: {file_path}")
        
        try:
            # Intentar leer como texto
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
            
            # Si tiene contenido de texto razonable, procesarlo
            if len(text) > 10 and len(text) < 10000:  # Tamaño razonable para texto
                logger.info(f"Archivo CDR contiene texto: {len(text)} caracteres")
                return FileProcessorService._parse_document_text(text)
            else:
                logger.warning(f"Archivo CDR tiene tamaño de texto inusual: {len(text)} caracteres")
                return {}
                
        except Exception as e:
            logger.error(f"Error procesando CDR como texto: {e}")
            return {}
    
    
    @staticmethod
    def extract_info_from_cdr(file_path: str) -> Dict[str, Any]:
        logger.info(f"Procesando archivo CDR: {file_path}")
        info = {}
        """
        Extrae información de archivos CDR (CorelDRAW)
        
        MEJORADO V4.0:
        - Mejor detección de versión
        - Múltiples métodos de extracción
        - Fallback mejorado
        - Context managers
        
        Args:
            file_path: Ruta al archivo CDR
            
        Returns:
            Dict con información extraída
        """
        file_type = FileProcessorService.detect_file_type(file_path)
        
        try:
            import subprocess
            result = subprocess.run(
                ['exiftool', '-FileType', '-S', file_path],
                capture_output=True, text=True, timeout=10
            )
            if 'TXT' in result.stdout or 'Text' in result.stdout:
                logger.info("ExifTool detecta el archivo como texto, procesando como texto...")
                text_info = FileProcessorService.extract_info_from_text_cdr(file_path)
                if text_info:
                    text_info['extraction_method'] = 'cdr_as_text'
                    return text_info
        except Exception as e:
            logger.debug(f"Error consultando ExifTool: {e}")
                
                      
        
        if METRICS_AVAILABLE:
            active_processes.inc()
        
        logger.info(f"Procesando archivo CDR: {file_path}")
        info = {}
        
        try:
            # Detectar tipo y versión
            file_type = FileProcessorService.detect_file_type(file_path)
            info['file_type'] = 'CDR'
            info['cdr_version'] = file_type.get('cdr_version', 'Unknown')
            
            # MÉTODO 1: Extraer metadatos EXIF
            if EXIF_AVAILABLE:
                exif_info = FileProcessorService._extract_exif_metadata(file_path)
                info.update(exif_info)
            
            # MÉTODO 2: Extraer metadatos usando ExifTool (más completo)
            exiftool_info = FileProcessorService._extract_metadata_with_exiftool(file_path)
            for key, value in exiftool_info.items():
                if not info.get(key):
                    info[key] = value
            
            # MÉTODO 3: Intentar conversión a SVG y extracción de texto
            if not info.get('ruc') or not info.get('fecha_emision'):
                svg_info = FileProcessorService._extract_from_svg_conversion(file_path)
                for key, value in svg_info.items():
                    if not info.get(key):
                        info[key] = value
            
            # MÉTODO 4: Extraer thumbnail embebido y aplicar OCR
            if OCR_AVAILABLE and (not info.get('ruc') or not info.get('fecha_emision')):
                ocr_info = FileProcessorService._extract_from_cdr_thumbnail(file_path)
                for key, value in ocr_info.items():
                    if not info.get(key):
                        info[key] = value
            
            # MÉTODO 5: Parsear nombre del archivo (fallback)
            if not info.get('ruc') or not info.get('fecha_emision'):
                filename_info = FileProcessorService._extract_info_from_filename(
                    os.path.basename(file_path)
                )
                for key, value in filename_info.items():
                    if not info.get(key):
                        info[key] = value
            
            # Establecer método de extracción
            if info.get('ruc'):
                info['extraction_method'] = 'cdr_metadata'
            
            logger.info(f"Procesamiento CDR completado: {len(info)} campos extraídos")
            return info
            
        except Exception as e:
            logger.error(f"Error procesando CDR {file_path}: {e}", exc_info=True)
            raise CDRProcessingError(f"Error procesando archivo CDR: {e}")
        finally:
            if METRICS_AVAILABLE:
                active_processes.dec()
    
    @staticmethod
    def _extract_exif_metadata(file_path: str) -> Dict[str, Any]:
        """Extrae metadatos EXIF de CDR"""
        info = {}
        
        if not EXIF_AVAILABLE:
            return info
        
        try:
            with open(file_path, 'rb') as f:
                tags = exifread.process_file(f, details=False)
                
                for tag, value in tags.items():
                    tag_str = str(tag).lower()
                    value_str = str(value)
                    
                    # Buscar información relevante en metadatos
                    if 'author' in tag_str or 'creator' in tag_str:
                        if not info.get('razon_social'):
                            info['razon_social'] = value_str
                    
                    if 'date' in tag_str:
                        parsed_date = FileProcessorService._parse_date(value_str)
                        if parsed_date and not info.get('fecha_emision'):
                            info['fecha_emision'] = parsed_date
            
            logger.debug(f"Metadatos EXIF extraídos: {len(tags)} tags")
        except Exception as e:
            logger.debug(f"Error extrayendo EXIF de CDR: {e}")
        
        return info
    
    @staticmethod
    def _extract_metadata_with_exiftool(file_path: str) -> Dict[str, Any]:
        """
        Extrae metadatos usando ExifTool (herramienta externa)
        
        Args:
            file_path: Ruta al archivo
            
        Returns:
            Diccionario con metadatos
        """
        metadata = {}
        info = {}
        
        try:
            # Buscar ExifTool
            exiftool_cmd = 'exiftool'
            if platform.system() == 'Windows':
                exiftool_cmd = 'exiftool.exe'
            
            # Ejecutar ExifTool
            result = subprocess.run(
                [exiftool_cmd, '-j', '-charset', 'utf8', file_path],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                import json
                data = json.loads(result.stdout)
                if data and len(data) > 0:
                    metadata = data[0]
                    
                    # Buscar campos relevantes
                    for key, value in metadata.items():
                        key_lower = key.lower()
                        
                        if 'creator' in key_lower or 'author' in key_lower:
                            if not info.get('razon_social'):
                                info['razon_social'] = str(value)
                        
                        if 'date' in key_lower or 'created' in key_lower:
                            parsed_date = FileProcessorService._parse_date(str(value))
                            if parsed_date and not info.get('fecha_emision'):
                                info['fecha_emision'] = parsed_date
                    
                    logger.debug(f"ExifTool extrajo {len(metadata)} metadatos")
        
        except FileNotFoundError:
            logger.debug("ExifTool no encontrado en el sistema")
        except subprocess.TimeoutExpired:
            logger.warning("ExifTool timeout")
        except Exception as e:
            logger.debug(f"Error ejecutando ExifTool: {e}")
        
        return info
    
    @staticmethod
    def _extract_from_svg_conversion(file_path: str) -> Dict[str, Any]:
        """
        Intenta convertir CDR a SVG y extraer texto
        
        Args:
            file_path: Ruta al archivo CDR
            
        Returns:
            Dict con información extraída
        """
        info = {}
        
        try:
            # Buscar Inkscape
            inkscape_cmd = FileProcessorService._find_inkscape()
            
            if not inkscape_cmd:
                logger.debug("Inkscape no encontrado")
                return info
            
            with temporary_file(suffix='.svg') as svg_path:
                # Convertir CDR a SVG
                result = subprocess.run(
                    [inkscape_cmd, file_path, '--export-filename=' + svg_path,
                     '--export-type=svg'],
                    capture_output=True,
                    text=True,
                    timeout=60
                )
                
                if result.returncode == 0 and os.path.exists(svg_path):
                    # Leer SVG y extraer texto
                    with open(svg_path, 'r', encoding='utf-8') as f:
                        svg_content = f.read()
                    
                    # Extraer texto de elementos SVG
                    text = re.sub(r'<[^>]+>', ' ', svg_content)
                    text = re.sub(r'\s+', ' ', text).strip()
                    
                    if text:
                        parsed_info = FileProcessorService._parse_document_text(text)
                        info.update(parsed_info)
                        logger.debug("Información extraída de SVG convertido")
        
        except subprocess.TimeoutExpired:
            logger.warning("Conversión SVG timeout")
        except Exception as e:
            logger.debug(f"Error convirtiendo CDR a SVG: {e}")
        
        return info
    
    @staticmethod
    def _find_inkscape() -> Optional[str]:
        """Busca el ejecutable de Inkscape en el sistema"""
        if platform.system() == 'Windows':
            possible_paths = [
                r'C:\Program Files\Inkscape\bin\inkscape.exe',
                r'C:\Program Files (x86)\Inkscape\bin\inkscape.exe',
            ]
            for path in possible_paths:
                if os.path.exists(path):
                    return path
        else:
            # Linux/Mac
            try:
                result = subprocess.run(['which', 'inkscape'], 
                                      capture_output=True, text=True)
                if result.returncode == 0:
                    return result.stdout.strip()
            except:
                pass
        
        return None
    
    @staticmethod
    def _extract_from_cdr_thumbnail(file_path: str) -> Dict[str, Any]:
        """
        Extrae thumbnail embebido de archivo CDR y aplica OCR
        
        Args:
            file_path: Ruta al archivo CDR
            
        Returns:
            Dict con información extraída
        """
        info = {}
        
        if not OCR_AVAILABLE:
            return info
        
        try:
            thumbnail = FileProcessorService._extract_cdr_thumbnail(file_path)
            if thumbnail:
                with image_resource(thumbnail) as img:
                    ocr_info = FileProcessorService._ocr_image_with_retry(img)
                    info.update(ocr_info)
                    logger.debug("OCR aplicado a thumbnail de CDR")
        except Exception as e:
            logger.debug(f"Error en OCR de thumbnail: {e}")
        
        return info
    
    @staticmethod
    def _extract_cdr_thumbnail(file_path: str) -> Optional[Image.Image]:
        """
        Extrae thumbnail embebido de archivo CDR
        
        Args:
            file_path: Ruta al archivo CDR
            
        Returns:
            Imagen PIL o None
        """
        try:
            # Los archivos CDR a menudo tienen thumbnails embebidos
            # Buscar en la estructura RIFF
            with open(file_path, 'rb') as f:
                data = f.read()
                
                # Buscar patrones de imágenes embebidas (JPEG, PNG)
                # JPEG signature
                jpeg_start = data.find(b'\xff\xd8\xff')
                if jpeg_start != -1:
                    jpeg_end = data.find(b'\xff\xd9', jpeg_start) + 2
                    if jpeg_end > jpeg_start:
                        img_data = data[jpeg_start:jpeg_end]
                        return Image.open(io.BytesIO(img_data))
                
                # PNG signature
                png_start = data.find(b'\x89PNG\r\n\x1a\n')
                if png_start != -1:
                    # Buscar fin de PNG (IEND)
                    png_end = data.find(b'IEND', png_start) + 8
                    if png_end > png_start:
                        img_data = data[png_start:png_end]
                        return Image.open(io.BytesIO(img_data))
        
        except Exception as e:
            logger.debug(f"Error extrayendo thumbnail de CDR: {e}")
        
        return None
    
    @staticmethod
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(OCRError)
    )
    def _ocr_image_with_retry(image: Image.Image) -> Dict[str, Any]:
        """
        Aplica OCR a una imagen con reintentos automáticos
        
        Args:
            image: Imagen PIL
            
        Returns:
            Dict con información extraída
        """
        if METRICS_AVAILABLE:
            ocr_attempts.inc()
        
        try:
            if FileProcessorService.TESSERACT_CMD:
                pytesseract.pytesseract.tesseract_cmd = FileProcessorService.TESSERACT_CMD
            
            # Intentar diferentes configuraciones OCR
            best_text = ""
            best_quality = 0
            
            # Preprocesar imagen
            processed_images = FileProcessorService._preprocess_image_multiple_methods(image)
            
            for method_name, processed_img in processed_images.items():
                for config_name, config in FileProcessorService.OCR_CONFIGS.items():
                    try:
                        text = pytesseract.image_to_string(processed_img, lang='spa', config=config)
                        quality = FileProcessorService._evaluate_text_quality(text)
                        
                        if quality > best_quality:
                            best_text = text
                            best_quality = quality
                            
                    except Exception as e:
                        logger.debug(f"Error en OCR con {method_name}/{config_name}: {e}")
                        continue
            
            if best_quality < 30:
                if METRICS_AVAILABLE:
                    ocr_failures.inc()
                raise OCRError(f"Calidad de OCR muy baja: {best_quality}/100")
            
            return FileProcessorService._parse_document_text(best_text)
            
        except pytesseract.TesseractError as e:
            if METRICS_AVAILABLE:
                ocr_failures.inc()
            logger.error(f"Error de Tesseract: {e}")
            raise OCRError(f"Error de Tesseract: {e}")
        except Exception as e:
            if METRICS_AVAILABLE:
                ocr_failures.inc()
            logger.error(f"Error en OCR: {e}")
            raise OCRError(f"Error en OCR: {e}")
    
    @staticmethod
    def extract_info_from_pdf(file_path: str) -> Dict[str, Any]:
        """
        Extrae información de PDF usando múltiples métodos
        
        MEJORAS V4.0:
        - Context managers
        - Mejor manejo de errores
        - Retry para OCR
        
        Args:
            file_path: Ruta al archivo PDF
            
        Returns:
            Diccionario con información extraída
        """
        if METRICS_AVAILABLE:
            active_processes.inc()
        
        try:
            if FileProcessorService.TESSERACT_CMD and OCR_AVAILABLE:
                pytesseract.pytesseract.tesseract_cmd = FileProcessorService.TESSERACT_CMD
            
            logger.debug(f"Procesando PDF: {file_path}")
            
            # MÉTODO 1: Intentar con pdfplumber (más robusto)
            text = FileProcessorService._extract_text_with_pdfplumber(file_path)
            text_quality = FileProcessorService._evaluate_text_quality(text)
            logger.debug(f"pdfplumber - Calidad: {text_quality}/100")
            
            # MÉTODO 2: Si falla, intentar con PyPDF2
            if text_quality < 50:
                text2 = FileProcessorService._extract_text_from_pdf(file_path)
                quality2 = FileProcessorService._evaluate_text_quality(text2)
                logger.debug(f"PyPDF2 - Calidad: {quality2}/100")
                
                if quality2 > text_quality:
                    text = text2
                    text_quality = quality2
            
            # MÉTODO 3: Si la calidad sigue siendo baja, usar OCR
            if text_quality < 50 and OCR_AVAILABLE:
                logger.info(f"Texto de baja calidad ({text_quality}/100), usando OCR...")
                ocr_text = FileProcessorService._extract_text_from_pdf_with_ocr(file_path)
                ocr_quality = FileProcessorService._evaluate_text_quality(ocr_text)
                logger.debug(f"OCR - Calidad: {ocr_quality}/100")
                
                if ocr_quality > text_quality:
                    text = ocr_text
                    logger.info("Usando texto de OCR")
            
            # PASO 4: Procesar el texto extraído
            if text:
                info = FileProcessorService._parse_document_text(text)
                logger.debug(f"Información extraída: {info}")
                return info
            else:
                logger.warning(f"No se pudo extraer texto de {file_path}")
                return {}
                
        except Exception as e:
            logger.error(f"Error procesando PDF {file_path}: {str(e)}", exc_info=True)
            return {}
        finally:
            if METRICS_AVAILABLE:
                active_processes.dec()
    
    @staticmethod
    def _extract_text_with_pdfplumber(file_path: str) -> str:
        """Extrae texto usando pdfplumber (más preciso)"""
        text = ""
        
        try:
            with pdfplumber.open(file_path) as pdf:
                # Procesar primeras 5 páginas
                for i, page in enumerate(pdf.pages[:5]):
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            logger.debug(f"pdfplumber extrajo {len(text)} caracteres")
        except Exception as e:
            logger.debug(f"Error con pdfplumber: {e}")
        
        return text
    
    @staticmethod
    def _extract_text_from_pdf(file_path: str) -> str:
        """Extrae texto con PyPDF2"""
        text = ""
        
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PdfReader(file)
                
                for i, page in enumerate(pdf_reader.pages[:5]):
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            logger.debug(f"PyPDF2 extrajo {len(text)} caracteres")
        except Exception as e:
            logger.error(f"Error con PyPDF2: {e}")
        
        return text
    
    @staticmethod
    def _extract_text_from_pdf_with_ocr(file_path: str) -> str:
        """Extrae texto de PDF usando OCR con retry"""
        if not OCR_AVAILABLE:
            return ""
        
        try:
            images = convert_from_path(file_path, dpi=300, first_page=1, last_page=3)
            logger.info(f"PDF convertido a {len(images)} imagen(es)")
            
            all_text = ""
            for i, image in enumerate(images):
                try:
                    with image_resource(image) as img:
                        ocr_info = FileProcessorService._ocr_image_with_retry(img)
                        # Extraer texto de los campos encontrados
                        text_parts = []
                        for key, value in ocr_info.items():
                            if isinstance(value, str):
                                text_parts.append(value)
                        all_text += " ".join(text_parts) + "\n"
                except OCRError as e:
                    logger.warning(f"OCR falló para página {i+1}: {e}")
                    continue
            
            return all_text
        except Exception as e:
            logger.error(f"Error en OCR de PDF: {e}")
            return ""
    
    @staticmethod
    def extract_info_from_image(file_path: str) -> Dict[str, Any]:
        """Extrae información de imagen usando OCR con retry"""
        if not OCR_AVAILABLE:
            return {}
        
        if METRICS_AVAILABLE:
            active_processes.inc()
        
        try:
            if FileProcessorService.TESSERACT_CMD:
                pytesseract.pytesseract.tesseract_cmd = FileProcessorService.TESSERACT_CMD
            
            with image_resource(file_path) as image:
                return FileProcessorService._ocr_image_with_retry(image)
                
        except OCRError as e:
            logger.error(f"Error procesando imagen: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error procesando imagen: {e}")
            return {}
        finally:
            if METRICS_AVAILABLE:
                active_processes.dec()
    
    @staticmethod
    def _preprocess_image_multiple_methods(image: Image.Image) -> Dict[str, Image.Image]:
        """Preprocesa imagen con múltiples métodos"""
        processed_images = {}
        
        try:
            processed_images['standard'] = FileProcessorService._preprocess_image(image)
            processed_images['high_contrast'] = FileProcessorService._preprocess_high_contrast(image)
            processed_images['aggressive'] = FileProcessorService._preprocess_aggressive(image)
        except Exception as e:
            logger.error(f"Error en preprocesamiento: {e}")
            processed_images['original'] = image.copy() if hasattr(image, 'copy') else image
        
        return processed_images
    
    @staticmethod
    def _preprocess_image(image: Image.Image) -> Image.Image:
        """Preprocesamiento estándar usando OpenCV"""
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            img_array = np.array(image)
            img_cv = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
            denoised = cv2.bilateralFilter(gray, 9, 75, 75)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(denoised)
            binary = cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                         cv2.THRESH_BINARY, 11, 2)
            
            return Image.fromarray(binary)
        except Exception as e:
            logger.error(f"Error preprocesamiento estándar: {e}")
            return image.copy() if hasattr(image, 'copy') else image
    
    @staticmethod
    def _preprocess_high_contrast(image: Image.Image) -> Image.Image:
        """Preprocesamiento alto contraste"""
        try:
            if image.mode != 'L':
                image = image.convert('L')
            
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(2.0)
            image = image.filter(ImageFilter.SHARPEN)
            img_array = np.array(image)
            _, binary = cv2.threshold(img_array, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            return Image.fromarray(binary)
        except Exception as e:
            logger.error(f"Error preprocesamiento alto contraste: {e}")
            return image.copy() if hasattr(image, 'copy') else image
    
    @staticmethod
    def _preprocess_aggressive(image: Image.Image) -> Image.Image:
        """Preprocesamiento agresivo con escalado"""
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            width, height = image.size
            if width < 2000:
                scale_factor = 2000 / width
                new_size = (int(width * scale_factor), int(height * scale_factor))
                image = image.resize(new_size, Image.Resampling.LANCZOS)
            
            img_array = np.array(image)
            img_cv = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
            denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
            kernel = np.ones((2, 2), np.uint8)
            morph = cv2.morphologyEx(denoised, cv2.MORPH_CLOSE, kernel)
            _, binary = cv2.threshold(morph, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            return Image.fromarray(binary)
        except Exception as e:
            logger.error(f"Error preprocesamiento agresivo: {e}")
            return image.copy() if hasattr(image, 'copy') else image
    
    @staticmethod
    def _evaluate_text_quality(text: str) -> int:
        """Evalúa calidad del texto extraído (0-100)"""
        if not text:
            return 0
        
        score = 0
        
        if len(text) > 100:
            score += 20
        elif len(text) > 50:
            score += 10
        
        keywords = ['RUC', 'FECHA', 'EMISION', 'RAZON', 'SOCIAL', 'CLIENTE', 'FACTURA', 'BOLETA']
        keyword_count = sum(1 for keyword in keywords if keyword in text.upper())
        score += min(keyword_count * 10, 40)
        
        valid_chars = sum(1 for c in text if c.isalnum() or c in ' .,;:-/\n')
        if len(text) > 0:
            valid_ratio = valid_chars / len(text)
            score += int(valid_ratio * 20)
        
        if any(c.isdigit() for c in text):
            score += 20
        
        return min(score, 100)
    
    @staticmethod
    def extract_info_from_xml(file_path: str) -> Dict[str, Any]:
        """
        Extrae información de XML (MEJORADO V4.0)
        
        MEJORAS:
        - Context managers
        - Mejor manejo de namespaces
        - Validación mejorada
        
        Args:
            file_path: Ruta al XML
            
        Returns:
            Diccionario con información
        """
        
        
        
        if METRICS_AVAILABLE:
            active_processes.inc()
        
        try:
            logger.debug(f"Procesando XML: {file_path}")
            
            # Validar que sea XML bien formado
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            info = {}
            
            # Detectar todos los namespaces
            namespaces = FileProcessorService._extract_xml_namespaces(root)
            logger.debug(f"Namespaces detectados: {list(namespaces.keys())}")
            
            # Namespaces comunes UBL
            default_namespaces = {
                'cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
                'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
                'ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
                'ds': 'http://www.w3.org/2000/09/xmldsig#',
            }
            
            # Combinar namespaces
            all_namespaces = {**default_namespaces, **namespaces}
            
            # EXTRAER RUC DEL EMISOR
            ruc_paths = [
                './/cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID',
                './/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID',
                './/cac:PartyTaxScheme/cbc:CompanyID',
                './/{*}AccountingSupplierParty/{*}Party/{*}PartyIdentification/{*}ID',
                './/RUC', './/ruc', './/Ruc',
                './/{*}RUC'
            ]
            
            for path in ruc_paths:
                try:
                    if '{*}' in path:
                        element = root.find(path)
                    else:
                        element = root.find(path, all_namespaces)
                    
                    if element is not None and element.text:
                        ruc = element.text.strip()
                        if FileProcessorService._is_valid_ruc(ruc):
                            info['ruc'] = ruc
                            logger.debug(f"RUC encontrado: {ruc}")
                            break
                except Exception as e:
                    logger.debug(f"Error buscando RUC en {path}: {e}")
                    continue
            
            # EXTRAER RAZÓN SOCIAL
            razon_paths = [
                './/cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName',
                './/cac:AccountingSupplierParty/cac:Party/cac:PartyName/cbc:Name',
                './/{*}AccountingSupplierParty/{*}Party/{*}PartyLegalEntity/{*}RegistrationName',
                './/RazonSocial', './/razon_social',
                './/{*}RazonSocial'
            ]
            
            for path in razon_paths:
                try:
                    if '{*}' in path:
                        element = root.find(path)
                    else:
                        element = root.find(path, all_namespaces)
                    
                    if element is not None and element.text:
                        info['razon_social'] = element.text.strip()
                        logger.debug(f"Razón social: {info['razon_social']}")
                        break
                except:
                    continue
            
            # EXTRAER FECHA DE EMISIÓN
            fecha_paths = [
                './/cbc:IssueDate',
                './/{*}IssueDate',
                './/FechaEmision', './/fecha_emision',
                './/{*}FechaEmision'
            ]

            fecha_encontrada = False
            for path in fecha_paths:
                try:
                    if '{*}' in path:
                        element = root.find(path)
                    else:
                        element = root.find(path, all_namespaces)
                    
                    if element is not None and element.text:
                        fecha_str = element.text.strip()
                        parsed_date = FileProcessorService._parse_date(fecha_str)
                        if parsed_date:
                            info['fecha_emision'] = parsed_date
                            logger.debug(f"Fecha desde XML: {parsed_date}")
                            fecha_encontrada = True
                            break
                except:
                    continue

            # Si no se encontró fecha en el XML, intentar extraer del nombre del archivo
            if not fecha_encontrada:
                filename = os.path.basename(file_path)
                fecha_from_name = FileProcessorService.extract_date_from_filename(filename)
                
                if fecha_from_name:
                    info['fecha_emision'] = fecha_from_name
                    logger.info(f"Fecha extraída del nombre de archivo: {fecha_from_name}")
                else:
                    logger.warning(f"No se pudo extraer fecha de {filename}, usando fecha actual")
                    info['fecha_emision'] = date.today()

            
            # EXTRAER NÚMERO DE DOCUMENTO
            numero_paths = [
                './/cbc:ID',
                './/{*}ID[@schemeID]',
                './/NumeroDocumento',
                './/{*}NumeroDocumento'
            ]
            
            for path in numero_paths:
                try:
                    if '{*}' in path:
                        element = root.find(path)
                    else:
                        element = root.find(path, all_namespaces)
                    
                    if element is not None and element.text:
                        info['numero_documento'] = element.text.strip()
                        logger.debug(f"Número documento: {info['numero_documento']}")
                        break
                except:
                    continue
            
            # EXTRAER TIPO DE DOCUMENTO
            tipo_paths = [
                './/cbc:InvoiceTypeCode',
                './/cbc:DocumentTypeCode',
                './/{*}InvoiceTypeCode',
                './/TipoDocumento',
                './/{*}TipoDocumento'
            ]
            
            for path in tipo_paths:
                try:
                    if '{*}' in path:
                        element = root.find(path)
                    else:
                        element = root.find(path, all_namespaces)
                    
                    if element is not None and element.text:
                        info['tipo_documento'] = element.text.strip()
                        logger.debug(f"Tipo documento: {info['tipo_documento']}")
                        break
                except:
                    continue
            
            info['extraction_method'] = 'xml_parsing'
            logger.info(f"XML procesado: {len(info)} campos extraídos")
            return info
            
        except ET.ParseError as e:
            logger.error(f"Error parsing XML {file_path}: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error procesando XML {file_path}: {e}", exc_info=True)
            return {}
        finally:
            if METRICS_AVAILABLE:
                active_processes.dec()
    
    @staticmethod
    def _extract_xml_namespaces(root: ET.Element) -> Dict[str, str]:
        """Extrae dinámicamente los namespaces del XML"""
        namespaces = {}
        
        # Obtener del root
        for prefix, uri in root.attrib.items():
            if prefix.startswith('{') and prefix.endswith('}xmlns'):
                ns_prefix = prefix.split('}')[1]
                namespaces[ns_prefix] = uri
        
        # Buscar en el tag del root
        if root.tag.startswith('{'):
            uri = root.tag[1:root.tag.index('}')]
            namespaces[''] = uri
        
        return namespaces
    
    @staticmethod
    def _parse_document_text(text: str) -> Dict[str, Any]:
        """Parsea texto extraído buscando patrones"""
        info = {}
        
        if not text:
            return info
        
        text = text.upper()
        text = text.replace('\n', ' ').replace('\t', ' ').replace('\r', ' ')
        text = re.sub(r'\s+', ' ', text)
        
        # BUSCAR RUC
        for pattern in FileProcessorService.RUC_PATTERNS:
            match = re.search(pattern, text)
            if match:
                ruc = match.group(1) if match.groups() else match.group(0)
                if FileProcessorService._is_valid_ruc(ruc):
                    info['ruc'] = ruc
                    break
        
        # BUSCAR FECHA
        for pattern, format_type in FileProcessorService.FECHA_PATTERNS:
            match = re.search(pattern, text)
            if match:
                try:
                    groups = match.groups()
                    
                    if format_type == 'YYYYMMDD':
                        date_str = groups[0]
                        year = int(date_str[0:4])
                        month = int(date_str[4:6])
                        day = int(date_str[6:8])
                    elif format_type == 'YMD':
                        year, month, day = map(int, groups)
                    else:
                        day, month, year = map(int, groups)
                    
                    if 1 <= day <= 31 and 1 <= month <= 12 and 2000 <= year <= 2100:
                        info['fecha_emision'] = date(year, month, day)
                        break
                except:
                    continue
        
        # BUSCAR RAZÓN SOCIAL
        for pattern in FileProcessorService.RAZON_SOCIAL_PATTERNS:
            match = re.search(pattern, text)
            if match:
                razon = match.group(1).strip()
                razon = re.sub(r'\s+', ' ', razon)
                if 5 <= len(razon) <= 150:
                    info['razon_social'] = razon.title()
                    break
        
        return info
    
    @staticmethod
    def _extract_info_from_filename(filename: str) -> Dict[str, Any]:
        """Extrae información del nombre del archivo"""
        info = {}
        
        # BUSCAR RUC
        ruc_patterns = [
            r'([12]0\d{9})',
            r'RUC[_\-\s]*([12]0\d{9})',
            r'ruc[_\-\s]*([12]0\d{9})',
        ]
        
        for pattern in ruc_patterns:
            match = re.search(pattern, filename, re.IGNORECASE)
            if match:
                potential_ruc = match.group(1) if 'RUC' in pattern or 'ruc' in pattern else match.group(0)
                if FileProcessorService._is_valid_ruc(potential_ruc):
                    info['ruc'] = potential_ruc
                    break
        
        # BUSCAR FECHA
        date_patterns = [
            (r'(\d{4})[_\-](\d{1,2})[_\-](\d{1,2})', 'YMD'),
            (r'(\d{1,2})[_\-](\d{1,2})[_\-](\d{4})', 'DMY'),
            (r'(\d{8})', 'YYYYMMDD'),
        ]
        
        for pattern, format_type in date_patterns:
            match = re.search(pattern, filename)
            if match:
                try:
                    groups = match.groups()
                    
                    if format_type == 'YYYYMMDD':
                        date_str = groups[0]
                        year = int(date_str[0:4])
                        month = int(date_str[4:6])
                        day = int(date_str[6:8])
                    elif format_type == 'YMD':
                        year, month, day = map(int, groups)
                    else:
                        day, month, year = map(int, groups)
                    
                    parsed_date = date(year, month, day)
                    
                    if FileProcessorService._is_valid_date(parsed_date):
                        info['fecha_emision'] = parsed_date
                        break
                except:
                    continue
        
        return info
    
    @staticmethod
    def _is_valid_ruc(ruc: str) -> bool:
        """Valida RUC peruano"""
        if not ruc or not isinstance(ruc, str):
            return False
        if len(ruc) != 11:
            return False
        if not ruc.isdigit():
            return False
        if not (ruc.startswith('10') or ruc.startswith('20')):
            return False
        return True
    
    @staticmethod
    def _is_valid_date(fecha: date) -> bool:
        """Valida fecha razonable"""
        if not fecha:
            return False
        if fecha > date.today():
            return False
        if fecha.year < (date.today().year - 20):
            return False
        return True
    
    @staticmethod
    def _parse_date(date_str: str) -> Optional[date]:
        """
        VERSIÓN MEJORADA: Parsea múltiples formatos de fecha
        
        Formatos soportados:
        - YYYY-MM-DD
        - DD/MM/YYYY
        - DD-MM-YYYY
        - YYYYMMDD
        - ISO 8601
        """
        if not date_str:
            return None
        
        date_str = date_str.strip()
        
        # Formatos a probar
        formats = [
            '%Y-%m-%d',           # 2019-03-15
            '%d/%m/%Y',           # 15/03/2019
            '%d-%m-%Y',           # 15-03-2019
            '%Y%m%d',             # 20190315
            '%Y-%m-%dT%H:%M:%S',  # ISO 8601
            '%d.%m.%Y',           # 15.03.2019
            '%Y/%m/%d',           # 2019/03/15
        ]
        
        for fmt in formats:
            try:
                parsed = datetime.strptime(date_str, fmt).date()
                
                # Validar que la fecha esté en un rango razonable
                current_year = datetime.now().year
                if 2000 <= parsed.year <= current_year + 1:
                    return parsed
                else:
                    logger.warning(f"Fecha fuera de rango: {parsed}")
                    return None
                    
            except ValueError:
                continue
        
        logger.debug(f"No se pudo parsear fecha: {date_str}")
        return None