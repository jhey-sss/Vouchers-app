from app import db
from app.utils.timezone_utils import get_peru_now

class Archivo(db.Model):
    """
    Modelo para registrar cada archivo físico asociado a una boleta
    
    Atributos:
    - id: Identificador único
    - nombre_archivo: Nombre original del archivo
    - tipo_archivo: Extensión del archivo (.pdf, .xml, .cdr)
    - categoria_archivo: Categoría del archivo (documento, imagen, comprimido)
    - ruta_nas: Ruta completa donde está guardado el archivo
    - tamano_archivo: Tamaño en bytes
    - boleta_id: Referencia a la boleta (llave foránea)
    - activo: Estado del registro (True=activo, False=dado de baja)
    - fecha_subida: Cuándo se subió el archivo
    - fecha_baja: Cuándo se dio de baja (si aplica)
    """
    __tablename__ = 'archivo'
    
    # Categorías de archivos
    CATEGORIA_DOCUMENTO = 'documento'
    CATEGORIA_IMAGEN = 'imagen'
    CATEGORIA_COMPRIMIDO = 'comprimido'
    
    # Mapeo de extensiones a categorías
    EXTENSION_CATEGORIA_MAP = {
        '.pdf': CATEGORIA_DOCUMENTO,
        '.xml': CATEGORIA_DOCUMENTO,
        '.cdr': CATEGORIA_DOCUMENTO,
        '.jpg': CATEGORIA_IMAGEN,
        '.jpeg': CATEGORIA_IMAGEN,
        '.png': CATEGORIA_IMAGEN,
        '.tif': CATEGORIA_IMAGEN,
        '.tiff': CATEGORIA_IMAGEN,
        '.bmp': CATEGORIA_IMAGEN,
        '.gif': CATEGORIA_IMAGEN,
        '.webp': CATEGORIA_IMAGEN,
        '.zip': CATEGORIA_COMPRIMIDO,
        '.rar': CATEGORIA_COMPRIMIDO,
        '.7z': CATEGORIA_COMPRIMIDO,
    }
    
    # Campos de la tabla
    id = db.Column(db.Integer, primary_key=True)
    nombre_archivo = db.Column(db.String(255), nullable=False)
    tipo_archivo = db.Column(db.String(10), nullable=False, index=True)
    categoria_archivo = db.Column(db.String(20), nullable=False, index=True)
    ruta_nas = db.Column(db.Text, nullable=False)
    tamano_archivo = db.Column(db.BigInteger)
    boleta_id = db.Column(db.Integer, db.ForeignKey('boleta.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False, index=True)
    fecha_subida = db.Column(db.DateTime, default=get_peru_now)
    fecha_baja = db.Column(db.DateTime, nullable=True)
    
    def __init__(self, **kwargs):
        super(Archivo, self).__init__(**kwargs)
        # Determinar categoría automáticamente basándose en la extensión
        if self.tipo_archivo and not self.categoria_archivo:
            self.categoria_archivo = self.EXTENSION_CATEGORIA_MAP.get(
                self.tipo_archivo.lower(),
                self.CATEGORIA_DOCUMENTO  # por defecto
            )
    
    def dar_de_baja(self):
        """Marca el archivo como dado de baja"""
        self.activo = False
        self.fecha_baja = get_peru_now()
    
    def dar_de_alta(self):
        """Reactiva un archivo dado de baja"""
        self.activo = True
        self.fecha_baja = None
    
    def to_dict(self):
        """Convierte el objeto a diccionario para JSON"""
        return {
            'id': self.id,
            'nombre_archivo': self.nombre_archivo,
            'tipo_archivo': self.tipo_archivo,
            'categoria_archivo': self.categoria_archivo,
            'ruta_nas': self.ruta_nas,
            'tamano_archivo': self.tamano_archivo,
            'boleta_id': self.boleta_id,
            'activo': self.activo,
            'fecha_subida': self.fecha_subida.isoformat() if self.fecha_subida else None,
            'fecha_baja': self.fecha_baja.isoformat() if self.fecha_baja else None
        }
    
    def __repr__(self):
        estado = "Activo" if self.activo else "Inactivo"
        return f'<Archivo {self.nombre_archivo} ({self.tipo_archivo}) [{self.categoria_archivo}] - {estado}>'
