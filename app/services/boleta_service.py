import os
import shutil
import tempfile
import re
from datetime import date, datetime
from typing import List, Dict, Any, Tuple
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename
from flask import current_app
import logging

from app import db
from app.models import ClientRUC, Boleta, Archivo, RegistroSubida
from .file_processor import FileProcessorService
from .file_storage import FileStorageService

logger = logging.getLogger(__name__)



# Tipos de documento según SUNAT
TIPOS_DOCUMENTO = {
    '01': {'codigo': 'FAC', 'nombre': 'Factura', 'prefijos': ['F', 'FAC', 'FACT']},
    '03': {'codigo': 'BV', 'nombre': 'Boleta de Venta', 'prefijos': ['B', 'BOL', 'BV']},
    '07': {'codigo': 'NC', 'nombre': 'Nota de Crédito', 'prefijos': ['NC', 'NCRE']},
    '08': {'codigo': 'ND', 'nombre': 'Nota de Débito', 'prefijos': ['ND', 'NDEB']},
    '09': {'codigo': 'GR', 'nombre': 'Guía de Remisión', 'prefijos': ['GR', 'GUIA']},
    'RH': {'codigo': 'RH', 'nombre': 'Recibo por Honorarios', 'prefijos': ['RH', 'RECIBO']}
}

# Patrones de búsqueda para tipo de documento
PATRONES_TIPO_DOC = {
    'FAC': [
        r'FACTURA\s*ELECTR[OÓ]NICA',
        r'FACTURA',
        r'F\d{3}-\d+',
        r'TIPO.*01',
        r'(?:^|[^A-Z])FAC(?:TURA)?(?:[^A-Z]|$)'
    ],
    'BV': [
        r'BOLETA\s*DE\s*VENTA',
        r'BOLETA',
        r'B\d{3}-\d+',
        r'TIPO.*03',
        r'(?:^|[^A-Z])BOL(?:ETA)?(?:[^A-Z]|$)'
    ],
    'NC': [
        r'NOTA\s*DE\s*CR[EÉ]DITO',
        r'N/C',
        r'NC\d{3}-\d+',
        r'TIPO.*07',
        r'NOTA.*CREDITO'
    ],
    'ND': [
        r'NOTA\s*DE\s*D[EÉ]BITO',
        r'N/D',
        r'ND\d{3}-\d+',
        r'TIPO.*08',
        r'NOTA.*DEBITO'
    ],
    'GR': [
        r'GU[IÍ]A\s*DE\s*REMISI[OÓ]N',
        r'GUIA',
        r'GR\d{3}-\d+',
        r'TIPO.*09',
        r'REMISION'
    ],
    'RH': [
        r'RECIBO\s*POR\s*HONORARIOS',
        r'HONORARIOS',
        r'RH\d{3}-\d+',
        r'RECIBO.*HONORARIO'
    ]
}

# ============================================================================
# AGREGAR ESTE MÉTODO A LA CLASE BoletaService:
# ============================================================================

def detectar_tipo_documento(self, texto: str, nombre_archivo: str, xml_data: dict = None) -> str:
    """
    Detecta el tipo de documento basado en múltiples fuentes
    
    Args:
        texto: Texto extraído del documento
        nombre_archivo: Nombre del archivo
        xml_data: Datos extraídos del XML (si aplica)
        
    Returns:
        Código del tipo de documento (FAC, BV, NC, ND, GR, RH)
    """
    logger.info(f"Detectando tipo de documento para: {nombre_archivo}")
    
    # 1. PRIORIDAD: Si hay datos XML, usar el código de tipo
    if xml_data and 'tipo_documento' in xml_data:
        tipo_xml = xml_data['tipo_documento']
        if tipo_xml in TIPOS_DOCUMENTO:
            tipo_info = TIPOS_DOCUMENTO[tipo_xml]
            logger.info(f"Tipo detectado desde XML: {tipo_info['codigo']} - {tipo_info['nombre']}")
            return tipo_info['codigo']
    
    # 2. Buscar en el nombre del archivo
    nombre_upper = nombre_archivo.upper()
    for tipo_codigo, tipo_info in TIPOS_DOCUMENTO.items():
        for prefijo in tipo_info['prefijos']:
            if prefijo in nombre_upper:
                logger.info(f"Tipo detectado desde nombre archivo: {tipo_info['codigo']} - {tipo_info['nombre']}")
                return tipo_info['codigo']
    
    # 3. Buscar en el texto usando patrones
    if texto:
        texto_upper = texto.upper()
        
        # Buscar cada tipo de documento
        for tipo, patrones in PATRONES_TIPO_DOC.items():
            for patron in patrones:
                if re.search(patron, texto_upper, re.IGNORECASE):
                    logger.info(f"Tipo detectado desde texto con patrón '{patron}': {tipo}")
                    return tipo
    
    # 4. Valor por defecto: si no se pudo determinar
    logger.warning(f"No se pudo determinar tipo de documento para: {nombre_archivo}, usando FAC por defecto")
    return 'FAC'


def validar_tipo_documento_por_ruc(self, ruc: str, tipo_documento: str) -> Tuple[bool, str]:
    """
    Valida si el tipo de documento es válido para el tipo de RUC
    
    Args:
        ruc: RUC del cliente
        tipo_documento: Tipo de documento detectado
        
    Returns:
        Tupla (es_valido, mensaje)
    """
    # Determinar tipo de RUC
    if ruc.startswith('10'):
        tipo_ruc = 'RUC10'
        documentos_permitidos = ['RH', 'BV', 'FAC', 'NC', 'ND', 'GR']
    elif ruc.startswith('20'):
        tipo_ruc = 'RUC20'
        documentos_permitidos = ['FAC', 'BV', 'NC', 'ND', 'GR']
    else:
        return False, f"RUC inválido: debe empezar con 10 o 20"
    
    # Validar si el tipo de documento está permitido
    if tipo_documento not in documentos_permitidos:
        mensaje = f"El tipo de documento '{tipo_documento}' no está permitido para {tipo_ruc}. "
        mensaje += f"Documentos permitidos: {', '.join(documentos_permitidos)}"
        logger.warning(mensaje)
        return False, mensaje
    
    logger.info(f"Tipo de documento '{tipo_documento}' es válido para {tipo_ruc}")
    return True, "Válido"


def obtener_info_tipo_documento(self, tipo_documento: str) -> dict:
    """
    Obtiene información detallada sobre un tipo de documento
    
    Args:
        tipo_documento: Código del tipo de documento
        
    Returns:
        Diccionario con información del tipo
    """
    for codigo, info in TIPOS_DOCUMENTO.items():
        if info['codigo'] == tipo_documento:
            return {
                'codigo': info['codigo'],
                'nombre': info['nombre'],
                'codigo_sunat': codigo if codigo != 'RH' else None
            }
    
    return {
        'codigo': tipo_documento,
        'nombre': 'Documento Genérico',
        'codigo_sunat': None
    }


# ============================================================================
# MODIFICAR EL MÉTODO _extract_info_from_file EN BoletaService:
# ============================================================================

def _extract_info_from_file(self, temp_path: str, filename: str) -> Dict[str, Any]:
    """
    VERSIÓN MEJORADA: Extrae información de un archivo con detección de tipo de documento
    """
    logger.info(f"Extrayendo información de: {filename}")
    
    result = {
        'ruc': None,
        'razon_social': None,
        'fecha_emision': None,
        'tipo_documento': None,  # ← NUEVO
        'extraction_method': 'unknown',
        'raw_text': None
    }
    
    file_ext = os.path.splitext(filename)[1].lower()
    
    try:
        # PASO 1: Intentar extraer desde XML
        if file_ext == '.xml':
            logger.info("Detectado archivo XML, intentando parseo XML...")
            xml_info = self.file_processor.extract_from_xml(temp_path)
            
            if xml_info and xml_info.get('ruc'):
                logger.info(f"✓ Información extraída desde XML: RUC={xml_info.get('ruc')}")
                result.update(xml_info)
                result['extraction_method'] = 'xml_parsing'
                
                # Detectar tipo de documento
                result['tipo_documento'] = self.detectar_tipo_documento(
                    texto=xml_info.get('raw_text', ''),
                    nombre_archivo=filename,
                    xml_data=xml_info
                )
                
                return result
        
        # PASO 2: Intentar extraer desde PDF
        if file_ext == '.pdf':
            logger.info("Detectado archivo PDF, intentando extracción PDF...")
            pdf_info = self.file_processor.extract_from_pdf(temp_path)
            
            if pdf_info and pdf_info.get('ruc'):
                logger.info(f"✓ Información extraída desde PDF: RUC={pdf_info.get('ruc')}")
                result.update(pdf_info)
                result['extraction_method'] = 'pdf_extraction'
                
                # Detectar tipo de documento
                result['tipo_documento'] = self.detectar_tipo_documento(
                    texto=pdf_info.get('raw_text', ''),
                    nombre_archivo=filename
                )
                
                return result
        
        # PASO 3: Intentar extraer desde CDR
        if file_ext == '.cdr':
            logger.info("Detectado archivo CDR, intentando extracción...")
            cdr_info = self.file_processor.extract_from_cdr(temp_path)
            
            if cdr_info and cdr_info.get('ruc'):
                logger.info(f"✓ Información extraída desde CDR: RUC={cdr_info.get('ruc')}")
                result.update(cdr_info)
                result['extraction_method'] = 'cdr_extraction'
                
                # Detectar tipo de documento
                result['tipo_documento'] = self.detectar_tipo_documento(
                    texto=cdr_info.get('raw_text', ''),
                    nombre_archivo=filename
                )
                
                return result
        
        # PASO 4: Intentar OCR en imágenes
        if file_ext in self.IMAGE_EXTENSIONS:
            logger.info("Detectado archivo de imagen, intentando OCR...")
            ocr_info = self.file_processor.extract_from_image_ocr(temp_path)
            
            if ocr_info and ocr_info.get('ruc'):
                logger.info(f"✓ Información extraída desde OCR: RUC={ocr_info.get('ruc')}")
                result.update(ocr_info)
                result['extraction_method'] = 'ocr_image'
                
                # Detectar tipo de documento
                result['tipo_documento'] = self.detectar_tipo_documento(
                    texto=ocr_info.get('raw_text', ''),
                    nombre_archivo=filename
                )
                
                return result
        
        # PASO 5: Intentar extraer del nombre del archivo
        logger.info("Intentando extraer información del nombre del archivo...")
        filename_info = self.file_processor.extract_from_filename(filename)
        
        if filename_info and filename_info.get('ruc'):
            logger.info(f"✓ Información extraída del nombre: RUC={filename_info.get('ruc')}")
            result.update(filename_info)
            result['extraction_method'] = 'filename_parsing'
            
            # Detectar tipo de documento
            result['tipo_documento'] = self.detectar_tipo_documento(
                texto='',
                nombre_archivo=filename
            )
        else:
            logger.warning(f"✗ No se pudo extraer información de: {filename}")
            # Asignar tipo de documento por defecto
            result['tipo_documento'] = 'FAC'
        
        return result
        
    except Exception as e:
        logger.error(f"Error extrayendo información de {filename}: {str(e)}", exc_info=True)
        result['tipo_documento'] = 'FAC'  # Por defecto
        return result


# ============================================================================
# MODIFICAR EL MÉTODO _get_or_create_boleta EN BoletaService:
# ============================================================================

def _get_or_create_boleta(self, ruc: str, fecha_emision: date, 
                          tipo_documento: str = None) -> Boleta:
    """
    VERSIÓN MEJORADA: Incluye tipo de documento
    """
    # Asegurar que el cliente existe
    cliente = ClientRUC.query.filter_by(ruc=ruc).first()
    if not cliente:
        raise ValueError(f"Cliente con RUC {ruc} no encontrado")
    
    # Validar tipo de documento para el tipo de RUC
    if tipo_documento:
        es_valido, mensaje = self.validar_tipo_documento_por_ruc(ruc, tipo_documento)
        if not es_valido:
            logger.warning(f"Validación de tipo de documento falló: {mensaje}")
            # Continuar pero loggear la advertencia
    
    # Crear nombre de boleta
    tipo_str = tipo_documento if tipo_documento else 'DOC'
    nombre_boleta = f"{tipo_str}_{ruc}_{fecha_emision.strftime('%Y%m%d')}"
    
    # Buscar boleta existente
    boleta = Boleta.query.filter_by(
        nombre_boleta=nombre_boleta,
        cliente_ruc_id=cliente.id
    ).first()
    
    if not boleta:
        # Crear nueva boleta
        boleta = Boleta(
            nombre_boleta=nombre_boleta,
            fecha_emision=fecha_emision,
            cliente_ruc_id=cliente.id,
            tipo_documento=tipo_documento
        )
        db.session.add(boleta)
        db.session.flush()
        logger.info(f"Nueva boleta creada: {nombre_boleta} (Tipo: {tipo_documento})")
    else:
        # Actualizar tipo de documento si no estaba definido
        if not boleta.tipo_documento and tipo_documento:
            boleta.tipo_documento = tipo_documento
            logger.info(f"Tipo de documento actualizado en boleta: {tipo_documento}")
    
    return boleta






class BoletaService:
    """
    Servicio principal para la lógica de negocio de boletas
    
    VERSIÓN 3.0 - MEJORAS IMPLEMENTADAS:
    =====================================
    1. Soporte completo para archivos CDR (CorelDRAW)
    2. Soporte mejorado para PDF (múltiples motores)
    3. Soporte robusto para XML (UBL 2.0, 2.1)
    4. Múltiples intentos de extracción (texto + OCR + filename + metadata)
    5. Detección automática de tipo de archivo
    6. Mejor manejo de errores con reintentos
    7. Extracción más robusta de información
    8. Validaciones mejoradas
    9. Logging detallado para debugging
    10. Transacciones de base de datos más seguras
    11. Compatible con Windows y Linux (ARM64/x86_64)
    """
    
    # Extensiones de archivo soportadas
    DOCUMENT_EXTENSIONS = {'.pdf', '.xml', '.cdr'}
    IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif', '.webp'}
    COMPRESSED_EXTENSIONS = {'.zip', '.rar', '.7z'}
    
    # Configuración
    MAX_FILENAME_LENGTH = 255
    MIN_RUC_LENGTH = 11
    MAX_RUC_LENGTH = 11
    
    def __init__(self):
        """Inicializar el servicio con sus dependencias"""
        self.file_storage = FileStorageService(current_app.config['BASE_STORAGE_PATH'])
        self.file_processor = FileProcessorService()
    
    def process_uploaded_files(self, files: List[FileStorage], user_ip: str = None) -> Dict[str, Any]:
        """
        Procesa una lista de archivos subidos
        
        Args:
            files: Lista de archivos subidos
            user_ip: IP del usuario que sube los archivos
            
        Returns:
            Diccionario con resultados del procesamiento
        """
        results = {
            'success': [],
            'errors': [],
            'warnings': [],
            'total_processed': 0,
            'successful_uploads': 0,
            'failed_uploads': 0
        }
        
        temp_dir = tempfile.mkdtemp(dir=current_app.config.get('TEMP_UPLOAD_PATH', tempfile.gettempdir()))
        
        try:
            logger.info(f"Iniciando procesamiento de {len(files)} archivos")
            
            for i, file in enumerate(files, 1):
                logger.info(f"Procesando archivo {i}/{len(files)}: {file.filename}")
                
                # Validar archivo
                if not self._is_allowed_file(file.filename):
                    error_msg = f"Tipo de archivo no permitido: {file.filename}"
                    results['errors'].append(error_msg)
                    results['failed_uploads'] += 1
                    logger.warning(error_msg)
                    continue
                
                # Validar tamaño
                if not self._is_valid_size(file):
                    error_msg = f"Archivo muy grande: {file.filename}"
                    results['errors'].append(error_msg)
                    results['failed_uploads'] += 1
                    logger.warning(error_msg)
                    continue
                
                # Guardar temporalmente
                safe_filename = secure_filename(file.filename)
                if len(safe_filename) > self.MAX_FILENAME_LENGTH:
                    safe_filename = safe_filename[:self.MAX_FILENAME_LENGTH]
                
                temp_file_path = os.path.join(temp_dir, safe_filename)
                
                try:
                    file.save(temp_file_path)
                    logger.debug(f"Archivo guardado temporalmente en: {temp_file_path}")
                except Exception as e:
                    error_msg = f"Error guardando {file.filename}: {str(e)}"
                    results['errors'].append(error_msg)
                    results['failed_uploads'] += 1
                    logger.error(error_msg, exc_info=True)
                    continue
                
                # Procesar archivo
                file_results = self._process_single_file(temp_file_path, user_ip)
                
                # Agregar resultados
                if file_results['success']:
                    results['success'].extend(file_results['success'])
                    results['successful_uploads'] += len(file_results['success'])
                if file_results['errors']:
                    results['errors'].extend(file_results['errors'])
                    results['failed_uploads'] += len(file_results['errors'])
                if file_results.get('warnings'):
                    results['warnings'].extend(file_results['warnings'])
                
                results['total_processed'] += 1
            
            logger.info(f"Procesamiento completado. Éxitos: {results['successful_uploads']}, Errores: {results['failed_uploads']}")
                
        except Exception as e:
            error_msg = f"Error general en procesamiento de archivos: {str(e)}"
            results['errors'].append(error_msg)
            logger.error(error_msg, exc_info=True)
        finally:
            # Limpiar directorio temporal
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
                logger.debug(f"Directorio temporal eliminado: {temp_dir}")
            except Exception as e:
                logger.warning(f"No se pudo eliminar directorio temporal: {str(e)}")
        
        return results
    
    def _process_single_file(self, file_path: str, user_ip: str = None) -> Dict[str, Any]:
        """
        Procesa un archivo individual
        
        Args:
            file_path: Ruta al archivo
            user_ip: IP del usuario
            
        Returns:
            Diccionario con resultados
        """
        results = {'success': [], 'errors': [], 'warnings': []}
        filename = os.path.basename(file_path)
        file_extension = os.path.splitext(filename)[1].lower()
        
        logger.debug(f"Procesando archivo individual: {filename} (extensión: {file_extension})")
        
        try:
            # Si es archivo comprimido, extraer
            if file_extension in self.COMPRESSED_EXTENSIONS:
                logger.info(f"Archivo comprimido detectado: {filename}")
                extract_dir = tempfile.mkdtemp()
                
                try:
                    extracted_files = self.file_storage.extract_compressed_file(file_path, extract_dir)
                    logger.info(f"{len(extracted_files)} archivos extraídos de {filename}")
                    
                    for extracted_file in extracted_files:
                        if os.path.isfile(extracted_file):
                            file_results = self._process_document_file(extracted_file, user_ip)
                            results['success'].extend(file_results['success'])
                            results['errors'].extend(file_results['errors'])
                            if file_results.get('warnings'):
                                results['warnings'].extend(file_results['warnings'])
                except Exception as e:
                    error_msg = f"Error extrayendo {filename}: {str(e)}"
                    results['errors'].append(error_msg)
                    logger.error(error_msg, exc_info=True)
                finally:
                    shutil.rmtree(extract_dir, ignore_errors=True)
                
            else:
                # Procesar archivo directo
                file_results = self._process_document_file(file_path, user_ip)
                results['success'].extend(file_results['success'])
                results['errors'].extend(file_results['errors'])
                if file_results.get('warnings'):
                    results['warnings'].extend(file_results['warnings'])
                
        except Exception as e:
            error_msg = f"Error procesando {filename}: {str(e)}"
            results['errors'].append(error_msg)
            logger.error(error_msg, exc_info=True)
        
        return results
    
    def _process_document_file(self, file_path: str, user_ip: str = None) -> Dict[str, Any]:
        """
        Procesa un archivo de documento individual (V3.0 - CON SOPORTE CDR)
        
        Args:
            file_path: Ruta al archivo
            user_ip: IP del usuario
            
        Returns:
            Diccionario con resultados
        """
        results = {'success': [], 'errors': [], 'warnings': []}
        filename = os.path.basename(file_path)
        file_extension = os.path.splitext(filename)[1].lower()
        
        logger.debug(f"Procesando documento: {filename}")
        
        try:
            # PASO 1: Detectar tipo de archivo
            file_type_info = self.file_processor.detect_file_type(file_path)
            logger.debug(f"Tipo detectado: {file_type_info}")
            
            # PASO 2: Extraer información según tipo de archivo
            file_info = self._extract_file_info(file_path, file_extension, file_type_info)
            
            logger.debug(f"Información extraída de {filename}: {file_info}")
            
            # PASO 3: Validar información mínima
            if not file_info.get('ruc'):
                error_msg = (
                    f"No se pudo extraer RUC de {filename}. "
                    f"Método usado: {file_info.get('extraction_method', 'unknown')}. "
                    f"Tipo: {file_type_info.get('description', 'unknown')}"
                )
                results['errors'].append(error_msg)
                logger.warning(error_msg)
                return results
            
            # Validar RUC
            if not self._is_valid_ruc(file_info['ruc']):
                error_msg = f"RUC inválido en {filename}: {file_info['ruc']}"
                results['errors'].append(error_msg)
                logger.warning(error_msg)
                return results
            
            # PASO 4: Manejar fecha de emisión
            if not file_info.get('fecha_emision'):
                # Intentar usar fecha actual como fallback
                file_info['fecha_emision'] = date.today()
                warning_msg = f"No se pudo extraer fecha de {filename}, usando fecha actual"
                results['warnings'].append(warning_msg)
                logger.warning(warning_msg)
            
            # Validar fecha
            if not self._is_valid_date(file_info['fecha_emision']):
                error_msg = f"Fecha inválida en {filename}: {file_info['fecha_emision']}"
                results['errors'].append(error_msg)
                logger.warning(error_msg)
                return results
            
            # PASO 5: Buscar o crear cliente
            cliente = self._get_or_create_client(
                file_info['ruc'],
                file_info.get('razon_social', '')
            )
            
            # PASO 6: Crear estructura de directorios
            target_directory = self.file_storage.create_directory_structure(
                file_info['ruc'],
                file_info['fecha_emision']
            )
            
            # PASO 7: Mover archivo a ubicación final
            final_path = self.file_storage.move_file_to_final_location(
                file_path,
                target_directory,
                filename
            )
            
            # PASO 8: Buscar o crear boleta
            boleta = self._get_or_create_boleta(
                cliente,
                filename,
                file_info['fecha_emision']
            )
            
            # PASO 9: Crear registro de archivo
            archivo = Archivo(
                nombre_archivo=filename,
                tipo_archivo=file_extension,
                ruta_nas=final_path,
                tamano_archivo=os.path.getsize(final_path),
                boleta_id=boleta.id
            )
            
            db.session.add(archivo)
            db.session.commit()
            
            logger.info(f"Archivo registrado en BD: {filename} (ID: {archivo.id})")
            
            # PASO 10: Crear registro de auditoría
            if user_ip:
                registro = RegistroSubida(
                    archivo_id=archivo.id,
                    usuario='sistema',
                    ip_origen=user_ip
                )
                db.session.add(registro)
                db.session.commit()
                logger.debug(f"Registro de auditoría creado para archivo {archivo.id}")
            
            # PASO 11: Registrar éxito
            results['success'].append({
                'filename': filename,
                'ruc': file_info['ruc'],
                'razon_social': file_info.get('razon_social', ''),
                'fecha_emision': file_info['fecha_emision'].isoformat(),
                'final_path': final_path,
                'archivo_id': archivo.id,
                'extraction_method': file_info.get('extraction_method', 'unknown'),
                'file_type': file_type_info.get('description', 'unknown')
            })
            
            logger.info(f"✓ Archivo procesado exitosamente: {filename} -> {final_path}")
            
        except Exception as e:
            error_msg = f"Error procesando {filename}: {str(e)}"
            results['errors'].append(error_msg)
            logger.error(error_msg, exc_info=True)
            db.session.rollback()
        
        return results
    
    def _extract_file_info(self, file_path: str, file_extension: str, file_type_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extrae información del archivo usando múltiples métodos (V3.0 - CON CDR)
        
        Intenta diferentes métodos en orden:
        1. Método específico del tipo de archivo (XML, PDF, CDR, imagen)
        2. Extracción del nombre del archivo
        3. OCR si es necesario
        
        Args:
            file_path: Ruta al archivo
            file_extension: Extensión del archivo
            file_type_info: Información del tipo de archivo detectado
            
        Returns:
            Diccionario con información extraída
        """
        file_info = {}
        
        # DETECCIÓN MEJORADA: Si es .cdr pero parece texto  
        
        try:
            logger.debug(f"Intentando extraer info de {os.path.basename(file_path)}")
            
            # Método 1: Según el tipo de archivo
            if file_extension == '.cdr':
            # Verificar tamaño (CDR reales son grandes)
                file_size = os.path.getsize(file_path)
                if file_size < 1024:  # Menos de 1KB, probablemente texto
                    logger.info(f"Archivo .cdr muy pequeño ({file_size} bytes), tratando como texto...")
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            text = f.read()
                        text_info = self.file_processor._parse_document_text(text)
                        if text_info:
                            file_info.update(text_info)
                            file_info['extraction_method'] = 'cdr_as_text_small'
                            return file_info
                    except Exception as e:
                        logger.debug(f"No se pudo procesar .cdr como texto: {e}")
        
            
            
            if file_extension == '.xml':
                file_info = self.file_processor.extract_info_from_xml(file_path)
                file_info['extraction_method'] = 'xml_parsing'
                logger.debug("Método: XML parsing")
                
            elif file_extension == '.pdf':
                file_info = self.file_processor.extract_info_from_pdf(file_path)
                file_info['extraction_method'] = 'pdf_extraction'
                logger.debug("Método: PDF extraction")
                
            elif file_extension == '.cdr' or file_type_info.get('is_cdr'):
                file_info = self.file_processor.extract_info_from_cdr(file_path)
                file_info['extraction_method'] = 'cdr_metadata'
                logger.debug("Método: CDR extraction")
                
            elif file_extension in self.IMAGE_EXTENSIONS:
                file_info = self.file_processor.extract_info_from_image(file_path)
                file_info['extraction_method'] = 'ocr_image'
                logger.debug("Método: OCR imagen")
            
            # Método 2: Si no hay RUC, intentar extraer del nombre del archivo
            if not file_info.get('ruc'):
                logger.debug("RUC no encontrado, intentando extraer del nombre del archivo")
                filename_info = self.file_processor._extract_info_from_filename(os.path.basename(file_path))
                
                if filename_info:
                    # Actualizar solo campos que no existan
                    for key, value in filename_info.items():
                        if not file_info.get(key):
                            file_info[key] = value
                    
                    if filename_info.get('ruc'):
                        file_info['extraction_method'] = 'filename_parsing'
                        logger.debug("RUC extraído del nombre del archivo")
            
            # Método 3: Log si no se pudo extraer información crítica
            if not file_info.get('ruc'):
                logger.warning(
                    f"No se pudo extraer RUC de {file_path} "
                    f"usando ningún método disponible"
                )
            
        except Exception as e:
            logger.error(f"Error extrayendo información de {file_path}: {str(e)}", exc_info=True)
        
        return file_info
    
    def _is_valid_ruc(self, ruc: str) -> bool:
        """Valida que un RUC sea válido"""
        if not ruc:
            return False
        if len(ruc) != self.MAX_RUC_LENGTH:
            return False
        if not ruc.isdigit():
            return False
        if not (ruc.startswith('10') or ruc.startswith('20')):
            return False
        return True
    
    def _is_valid_date(self, fecha: date) -> bool:
        """Valida que una fecha sea válida"""
        if not fecha:
            return False
        if fecha > date.today():
            return False
        if fecha.year < (date.today().year - 20):
            return False
        return True
    
    def _is_valid_size(self, file: FileStorage) -> bool:
        """Valida el tamaño de un archivo"""
        max_size = current_app.config.get('MAX_FILE_SIZE', 50 * 1024 * 1024)
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)
        return size <= max_size
    
    def _get_or_create_client(self, ruc: str, razon_social: str = None) -> ClientRUC:
        """Busca un cliente por RUC o lo crea si no existe"""
        cliente = ClientRUC.query.filter_by(ruc=ruc).first()
        
        if not cliente:
            cliente = ClientRUC(
                ruc=ruc,
                razon_social=razon_social or f"Cliente RUC {ruc}"
            )
            db.session.add(cliente)
            db.session.commit()
            logger.info(f"✓ Nuevo cliente creado: {ruc}")
        elif razon_social and razon_social != f"Cliente RUC {ruc}":
            if cliente.razon_social.startswith("Cliente RUC") or not cliente.razon_social:
                cliente.razon_social = razon_social
                db.session.commit()
                logger.info(f"✓ Razón social actualizada para {ruc}: {razon_social}")
        
        return cliente
    
    def _get_or_create_boleta(self, cliente: ClientRUC, filename: str, fecha_emision: date) -> Boleta:
        """Busca una boleta existente o crea una nueva"""
        boleta = Boleta.query.filter_by(
            cliente_ruc_id=cliente.id,
            fecha_emision=fecha_emision
        ).first()
        
        if not boleta:
            base_name = os.path.splitext(filename)[0]
            if len(base_name) > self.MAX_FILENAME_LENGTH:
                base_name = base_name[:self.MAX_FILENAME_LENGTH]
            
            boleta = Boleta(
                nombre_boleta=base_name,
                fecha_emision=fecha_emision,
                cliente_ruc_id=cliente.id
            )
            db.session.add(boleta)
            db.session.commit()
            logger.info(f"✓ Nueva boleta creada: {base_name} para {cliente.ruc}")
        
        return boleta
    
    def _is_allowed_file(self, filename: str) -> bool:
        """Verifica si el tipo de archivo está permitido"""
        if not filename:
            return False
        
        file_extension = os.path.splitext(filename)[1].lower()
        
        allowed_extensions = current_app.config.get('ALLOWED_EXTENSIONS', set())
        if allowed_extensions and file_extension in allowed_extensions:
            return True
        
        all_allowed = (
            self.DOCUMENT_EXTENSIONS | 
            self.IMAGE_EXTENSIONS | 
            self.COMPRESSED_EXTENSIONS
        )
        
        return file_extension in all_allowed
    
    def search_boletas(self, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Busca boletas con filtros opcionales"""
        query = db.session.query(Boleta).join(ClientRUC)
        
        if filters.get('ruc'):
            query = query.filter(ClientRUC.ruc == filters['ruc'])
        
        if filters.get('año'):
            query = query.filter(db.extract('year', Boleta.fecha_emision) == filters['año'])
        
        if filters.get('fecha_inicio'):
            try:
                fecha_inicio = datetime.strptime(filters['fecha_inicio'], '%Y-%m-%d').date()
                query = query.filter(Boleta.fecha_emision >= fecha_inicio)
            except ValueError:
                logger.warning(f"Formato de fecha_inicio inválido: {filters['fecha_inicio']}")
        
        if filters.get('fecha_fin'):
            try:
                fecha_fin = datetime.strptime(filters['fecha_fin'], '%Y-%m-%d').date()
                query = query.filter(Boleta.fecha_emision <= fecha_fin)
            except ValueError:
                logger.warning(f"Formato de fecha_fin inválido: {filters['fecha_fin']}")
        
        if filters.get('nombre_archivo'):
            query = query.join(Archivo).filter(
                Archivo.nombre_archivo.contains(filters['nombre_archivo'])
            )
        
        if filters.get('tipo_archivo'):
            query = query.join(Archivo).filter(
                Archivo.tipo_archivo == filters['tipo_archivo']
            )
        
        query = query.order_by(Boleta.fecha_emision.desc())
        
        try:
            boletas = query.all()
            logger.info(f"Búsqueda completada: {len(boletas)} resultados")
            return [boleta.to_dict() for boleta in boletas]
        except Exception as e:
            logger.error(f"Error en búsqueda: {str(e)}", exc_info=True)
            return []