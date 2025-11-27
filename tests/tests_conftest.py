# tests/conftest.py
# Fixtures compartidos para todos los tests

import pytest
import tempfile
import os
from app import create_app, db
from app.models import ClientRUC, Boleta, Archivo
from datetime import date, datetime


@pytest.fixture(scope='session')
def app():
    """
    Crea la aplicación Flask para testing
    """
    app = create_app('testing')
    
    # Configuración de testing
    app.config.update({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',  # Base de datos en memoria
        'WTF_CSRF_ENABLED': False,
        'SECRET_KEY': 'test-secret-key'
    })
    
    return app


@pytest.fixture(scope='function')
def client(app):
    """
    Cliente de test de Flask
    """
    return app.test_client()


@pytest.fixture(scope='function')
def db_session(app):
    """
    Sesión de base de datos para tests
    """
    with app.app_context():
        db.create_all()
        yield db.session
        db.session.remove()
        db.drop_all()


@pytest.fixture
def sample_client_ruc(db_session):
    """
    Crea un cliente RUC de prueba
    """
    cliente = ClientRUC(
        ruc='20123456789',
        razon_social='EMPRESA TEST SAC',
        direccion='AV. TEST 123',
        telefono='987654321',
        email='test@empresa.com'
    )
    db_session.add(cliente)
    db_session.commit()
    return cliente


@pytest.fixture
def sample_boleta(db_session, sample_client_ruc):
    """
    Crea una boleta de prueba
    """
    boleta = Boleta(
        numero_boleta='B001-00000001',
        fecha_emision=date(2024, 11, 5),
        monto_total=100.00,
        cliente_id=sample_client_ruc.id,
        estado='EMITIDA'
    )
    db_session.add(boleta)
    db_session.commit()
    return boleta


@pytest.fixture
def sample_archivo(db_session, sample_boleta):
    """
    Crea un archivo de prueba
    """
    archivo = Archivo(
        nombre_archivo='test_boleta.pdf',
        tipo_archivo='pdf',
        ruta_nas='/test/path/test_boleta.pdf',
        tamanio_bytes=1024,
        boleta_id=sample_boleta.id,
        fecha_subida=datetime.utcnow()
    )
    db_session.add(archivo)
    db_session.commit()
    return archivo


@pytest.fixture
def temp_dir():
    """
    Crea un directorio temporal para tests
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def sample_pdf_path(temp_dir):
    """
    Crea un archivo PDF de prueba
    """
    pdf_path = os.path.join(temp_dir, 'test.pdf')
    
    # Crear PDF mínimo válido
    pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/Resources <<
/Font <<
/F1 <<
/Type /Font
/Subtype /Type1
/BaseFont /Helvetica
>>
>>
>>
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj
4 0 obj
<<
/Length 44
>>
stream
BT
/F1 12 Tf
100 700 Td
(Test PDF) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000317 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
410
%%EOF"""
    
    with open(pdf_path, 'wb') as f:
        f.write(pdf_content)
    
    return pdf_path


@pytest.fixture
def sample_xml_path(temp_dir):
    """
    Crea un archivo XML UBL de prueba
    """
    xml_path = os.path.join(temp_dir, 'test.xml')
    
    xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
         xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
         xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
    <cbc:ID>B001-00000001</cbc:ID>
    <cbc:IssueDate>2024-11-05</cbc:IssueDate>
    <cac:AccountingSupplierParty>
        <cac:Party>
            <cac:PartyIdentification>
                <cbc:ID>20123456789</cbc:ID>
            </cac:PartyIdentification>
            <cac:PartyLegalEntity>
                <cbc:RegistrationName>EMPRESA TEST SAC</cbc:RegistrationName>
            </cac:PartyLegalEntity>
        </cac:Party>
    </cac:AccountingSupplierParty>
</Invoice>"""
    
    with open(xml_path, 'w', encoding='utf-8') as f:
        f.write(xml_content)
    
    return xml_path


@pytest.fixture
def sample_image_path(temp_dir):
    """
    Crea una imagen de prueba
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
        
        img_path = os.path.join(temp_dir, 'test.png')
        
        # Crear imagen con texto
        img = Image.new('RGB', (800, 600), color='white')
        draw = ImageDraw.Draw(img)
        
        # Agregar texto simulando factura
        text = """RUC: 20123456789
EMPRESA TEST SAC
FECHA EMISION: 05/11/2024
BOLETA: B001-00000001"""
        
        draw.text((50, 50), text, fill='black')
        img.save(img_path)
        
        return img_path
    except ImportError:
        pytest.skip("PIL no disponible para crear imagen de prueba")


@pytest.fixture
def mock_ocr_available(monkeypatch):
    """
    Mock para simular que OCR está disponible
    """
    import app.services.file_processor as fp
    monkeypatch.setattr(fp, 'OCR_AVAILABLE', True)


@pytest.fixture
def mock_ocr_unavailable(monkeypatch):
    """
    Mock para simular que OCR no está disponible
    """
    import app.services.file_processor as fp
    monkeypatch.setattr(fp, 'OCR_AVAILABLE', False)
