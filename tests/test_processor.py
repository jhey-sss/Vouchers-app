import pytest
import tempfile
import os
from datetime import date
from PIL import Image
import numpy as np

from app.services.file_processor import (
    FileProcessorService,
    FileProcessorError,
    CDRProcessingError,
    OCRError,
    temporary_file,
    image_resource
)


class TestContextManagers:
    """Tests para context managers"""
    
    def test_temporary_file_creates_and_deletes(self):
        """Verifica que temporary_file cree y elimine archivos"""
        file_path = None
        
        with temporary_file(suffix='.txt') as tmp_path:
            file_path = tmp_path
            # Verificar que existe
            assert os.path.exists(tmp_path)
            # Escribir algo
            with open(tmp_path, 'w') as f:
                f.write('test')
        
        # Verificar que fue eliminado
        assert not os.path.exists(file_path)
    
    def test_image_resource_with_path(self):
        """Verifica que image_resource maneje paths correctamente"""
        # Crear imagen temporal
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            img = Image.new('RGB', (100, 100), color='red')
            img.save(tmp.name)
            tmp_path = tmp.name
        
        try:
            with image_resource(tmp_path) as img:
                assert isinstance(img, Image.Image)
                assert img.size == (100, 100)
        finally:
            os.unlink(tmp_path)
    
    def test_image_resource_with_image_object(self):
        """Verifica que image_resource maneje objetos Image"""
        img = Image.new('RGB', (100, 100), color='blue')
        
        with image_resource(img) as managed_img:
            assert isinstance(managed_img, Image.Image)
            assert managed_img.size == (100, 100)


class TestFileTypeDetection:
    """Tests para detección de tipo de archivo"""
    
    def test_detect_pdf_by_extension(self):
        """Detecta PDF por extensión"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            result = FileProcessorService.detect_file_type(tmp_path)
            assert result['extension'] == '.pdf'
        finally:
            os.unlink(tmp_path)
    
    def test_detect_cdr_by_extension(self):
        """Detecta CDR por extensión"""
        with tempfile.NamedTemporaryFile(suffix='.cdr', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            result = FileProcessorService.detect_file_type(tmp_path)
            assert result['extension'] == '.cdr'
            assert result['is_cdr'] == True
        finally:
            os.unlink(tmp_path)
    
    def test_detect_cdr_by_signature(self):
        """Detecta CDR por signature RIFF"""
        with tempfile.NamedTemporaryFile(suffix='.cdr', delete=False) as tmp:
            # Escribir RIFF header simulado
            tmp.write(b'RIFF\x00\x00\x00\x00CDRf\x00\x00')
            tmp_path = tmp.name
        
        try:
            result = FileProcessorService.detect_file_type(tmp_path)
            assert result['is_cdr'] == True
            assert 'v16' in result['cdr_version']
        finally:
            os.unlink(tmp_path)


class TestRUCValidation:
    """Tests para validación de RUC"""
    
    def test_valid_ruc_person(self):
        """Valida RUC de persona natural"""
        assert FileProcessorService._is_valid_ruc('10123456789')
    
    def test_valid_ruc_company(self):
        """Valida RUC de empresa"""
        assert FileProcessorService._is_valid_ruc('20123456789')
    
    def test_invalid_ruc_length(self):
        """Rechaza RUC con longitud incorrecta"""
        assert not FileProcessorService._is_valid_ruc('123456789')
        assert not FileProcessorService._is_valid_ruc('201234567890')
    
    def test_invalid_ruc_prefix(self):
        """Rechaza RUC con prefijo inválido"""
        assert not FileProcessorService._is_valid_ruc('30123456789')
        assert not FileProcessorService._is_valid_ruc('00123456789')
    
    def test_invalid_ruc_non_numeric(self):
        """Rechaza RUC con caracteres no numéricos"""
        assert not FileProcessorService._is_valid_ruc('2012345678A')
        assert not FileProcessorService._is_valid_ruc('20-12345678')


class TestDateParsing:
    """Tests para parseo de fechas"""
    
    def test_parse_date_iso_format(self):
        """Parsea fecha en formato ISO"""
        result = FileProcessorService._parse_date('2024-05-15')
        assert result == date(2024, 5, 15)
    
    def test_parse_date_slash_format(self):
        """Parsea fecha con slashes"""
        result = FileProcessorService._parse_date('15/05/2024')
        assert result == date(2024, 5, 15)
    
    def test_parse_date_dash_format(self):
        """Parsea fecha con guiones"""
        result = FileProcessorService._parse_date('15-05-2024')
        assert result == date(2024, 5, 15)
    
    def test_parse_date_numeric_format(self):
        """Parsea fecha numérica"""
        result = FileProcessorService._parse_date('20240515')
        assert result == date(2024, 5, 15)
    
    def test_parse_invalid_date(self):
        """Retorna None para fecha inválida"""
        result = FileProcessorService._parse_date('invalid')
        assert result is None


class TestDateValidation:
    """Tests para validación de fechas"""
    
    def test_valid_recent_date(self):
        """Valida fecha reciente"""
        assert FileProcessorService._is_valid_date(date(2024, 1, 1))
    
    def test_invalid_future_date(self):
        """Rechaza fecha futura"""
        future_date = date(2030, 1, 1)
        assert not FileProcessorService._is_valid_date(future_date)
    
    def test_invalid_old_date(self):
        """Rechaza fecha muy antigua"""
        old_date = date(1990, 1, 1)
        assert not FileProcessorService._is_valid_date(old_date)


class TestTextQuality:
    """Tests para evaluación de calidad de texto"""
    
    def test_empty_text_quality(self):
        """Texto vacío tiene calidad 0"""
        assert FileProcessorService._evaluate_text_quality('') == 0
    
    def test_short_text_quality(self):
        """Texto corto sin keywords tiene baja calidad"""
        quality = FileProcessorService._evaluate_text_quality('abc def')
        assert quality < 30
    
    def test_text_with_keywords(self):
        """Texto con keywords tiene mayor calidad"""
        text = 'RUC 20123456789 FECHA EMISION 15/05/2024 RAZON SOCIAL'
        quality = FileProcessorService._evaluate_text_quality(text)
        assert quality > 50
    
    def test_text_with_numbers(self):
        """Texto con números mejora calidad"""
        quality = FileProcessorService._evaluate_text_quality('documento 123456')
        assert quality > 20


class TestTextParsing:
    """Tests para parseo de texto"""
    
    def test_parse_ruc_from_text(self):
        """Extrae RUC de texto"""
        text = 'RUC: 20123456789 CLIENTE: Test'
        result = FileProcessorService._parse_document_text(text)
        assert result['ruc'] == '20123456789'
    
    def test_parse_fecha_from_text(self):
        """Extrae fecha de texto"""
        text = 'FECHA DE EMISION: 15/05/2024'
        result = FileProcessorService._parse_document_text(text)
        assert result['fecha_emision'] == date(2024, 5, 15)
    
    def test_parse_razon_social_from_text(self):
        """Extrae razón social de texto"""
        text = 'RAZON SOCIAL: Empresa Test SAC RUC: 20123456789'
        result = FileProcessorService._parse_document_text(text)
        assert 'Empresa Test Sac' in result['razon_social']
    
    def test_parse_multiple_fields(self):
        """Extrae múltiples campos"""
        text = '''
        RUC: 20123456789
        RAZON SOCIAL: EMPRESA TEST SAC
        FECHA EMISION: 15/05/2024
        '''
        result = FileProcessorService._parse_document_text(text)
        assert result['ruc'] == '20123456789'
        assert result['fecha_emision'] == date(2024, 5, 15)
        assert 'razon_social' in result


class TestFilenameParsing:
    """Tests para extracción de información del nombre de archivo"""
    
    def test_extract_ruc_from_filename(self):
        """Extrae RUC del nombre de archivo"""
        filename = 'factura_20123456789_2024.pdf'
        result = FileProcessorService._extract_info_from_filename(filename)
        assert result['ruc'] == '20123456789'
    
    def test_extract_date_from_filename(self):
        """Extrae fecha del nombre de archivo"""
        filename = 'documento_2024-05-15.pdf'
        result = FileProcessorService._extract_info_from_filename(filename)
        assert result['fecha_emision'] == date(2024, 5, 15)
    
    def test_extract_ruc_and_date(self):
        """Extrae RUC y fecha del nombre"""
        filename = '20123456789_2024-05-15_factura.pdf'
        result = FileProcessorService._extract_info_from_filename(filename)
        assert result['ruc'] == '20123456789'
        assert result['fecha_emision'] == date(2024, 5, 15)


class TestImagePreprocessing:
    """Tests para preprocesamiento de imágenes"""
    
    @pytest.fixture
    def sample_image(self):
        """Crea una imagen de prueba"""
        return Image.new('RGB', (200, 200), color='white')
    
    def test_preprocess_standard(self, sample_image):
        """Preprocesamiento estándar produce imagen válida"""
        result = FileProcessorService._preprocess_image(sample_image)
        assert isinstance(result, Image.Image)
        assert result.size == sample_image.size
    
    def test_preprocess_high_contrast(self, sample_image):
        """Preprocesamiento alto contraste produce imagen válida"""
        result = FileProcessorService._preprocess_high_contrast(sample_image)
        assert isinstance(result, Image.Image)
    
    def test_preprocess_aggressive(self, sample_image):
        """Preprocesamiento agresivo escala imagen"""
        small_image = Image.new('RGB', (100, 100), color='white')
        result = FileProcessorService._preprocess_aggressive(small_image)
        assert isinstance(result, Image.Image)
        assert result.size[0] >= 2000
    
    def test_preprocess_multiple_methods(self, sample_image):
        """Preprocesamiento múltiple retorna varios resultados"""
        results = FileProcessorService._preprocess_image_multiple_methods(sample_image)
        assert isinstance(results, dict)
        assert len(results) >= 1
        assert 'standard' in results or 'original' in results


class TestXMLNamespaces:
    """Tests para extracción de namespaces XML"""
    
    def test_extract_namespaces_from_ubl(self):
        """Extrae namespaces de XML UBL"""
        xml_content = '''<?xml version="1.0" encoding="UTF-8"?>
        <Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
                 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
                 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
        </Invoice>
        '''
        
        with tempfile.NamedTemporaryFile(suffix='.xml', delete=False, mode='w') as tmp:
            tmp.write(xml_content)
            tmp_path = tmp.name
        
        try:
            import xml.etree.ElementTree as ET
            tree = ET.parse(tmp_path)
            root = tree.getroot()
            
            namespaces = FileProcessorService._extract_xml_namespaces(root)
            assert isinstance(namespaces, dict)
        finally:
            os.unlink(tmp_path)


class TestCDRVersionDetection:
    """Tests para detección de versión CDR"""
    
    def test_detect_cdr_v16(self):
        """Detecta CDR v16"""
        header = b'RIFF\x00\x00\x00\x00CDRf'
        version = FileProcessorService._detect_cdr_version(header)
        assert 'v16' in version
    
    def test_detect_cdr_v17(self):
        """Detecta CDR v17"""
        header = b'RIFF\x00\x00\x00\x00CDRg'
        version = FileProcessorService._detect_cdr_version(header)
        assert 'v17' in version
    
    def test_detect_unknown_version(self):
        """Maneja versión desconocida"""
        header = b'RIFF\x00\x00\x00\x00CDRZ'
        version = FileProcessorService._detect_cdr_version(header)
        assert 'Unknown' in version or '0x' in version


class TestExceptionHandling:
    """Tests para manejo de excepciones"""
    
    def test_file_processor_error(self):
        """FileProcessorError es exception válida"""
        with pytest.raises(FileProcessorError):
            raise FileProcessorError("Test error")
    
    def test_cdr_processing_error(self):
        """CDRProcessingError hereda de FileProcessorError"""
        with pytest.raises(FileProcessorError):
            raise CDRProcessingError("Test CDR error")
    
    def test_ocr_error(self):
        """OCRError hereda de FileProcessorError"""
        with pytest.raises(FileProcessorError):
            raise OCRError("Test OCR error")


# Tests de integración (requieren archivos reales)
class TestIntegration:
    """Tests de integración con archivos reales"""
    
    @pytest.mark.integration
    def test_process_sample_pdf(self):
        """Procesa PDF de ejemplo"""
        # Este test requiere un PDF real
        pytest.skip("Requiere archivo PDF de prueba")
    
    @pytest.mark.integration
    def test_process_sample_xml(self):
        """Procesa XML de ejemplo"""
        # Este test requiere un XML real
        pytest.skip("Requiere archivo XML de prueba")
    
    @pytest.mark.integration
    def test_process_sample_cdr(self):
        """Procesa CDR de ejemplo"""
        # Este test requiere un CDR real
        pytest.skip("Requiere archivo CDR de prueba")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
