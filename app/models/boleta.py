from app import db
from app.utils.timezone_utils import get_peru_now

class Boleta(db.Model):
    """
    Modelo para agrupar archivos que pertenecen a una misma boleta
    
    Atributos:
    - id: Identificador único
    - nombre_boleta: Nombre descriptivo de la boleta
    - fecha_emision: Fecha en que se emitió la boleta (extraída del documento)
    - cliente_ruc_id: Referencia al cliente (llave foránea)
    - tipo_documento: Tipo de documento (FAC, BV, RH, NC, ND, GR)
    - activo: Estado del registro (True=activo, False=dado de baja)
    - fecha_subida: Cuándo se subió al sistema
    - fecha_baja: Cuándo se dio de baja (si aplica)
    """
    __tablename__ = 'boleta'
    
    # Campos de la tabla
    id = db.Column(db.Integer, primary_key=True)
    nombre_boleta = db.Column(db.String(255), nullable=False)
    fecha_emision = db.Column(db.Date, nullable=False, index=True)
    cliente_ruc_id = db.Column(db.Integer, db.ForeignKey('client_ruc.id'), nullable=False)
    tipo_documento = db.Column(db.String(10), index=True)  # FAC, BV, RH, NC, ND, GR
    activo = db.Column(db.Boolean, default=True, nullable=False, index=True)
    fecha_subida = db.Column(db.DateTime, default=get_peru_now)
    fecha_baja = db.Column(db.DateTime, nullable=True)
    
    # Relación: una boleta puede tener muchos archivos
    archivos = db.relationship('Archivo', backref='boleta', lazy=True, cascade='all, delete-orphan')
    
    def dar_de_baja(self):
        """Marca la boleta como dada de baja"""
        self.activo = False
        self.fecha_baja = get_peru_now()
        # También dar de baja todos los archivos asociados
        for archivo in self.archivos:
            archivo.dar_de_baja()
    
    def dar_de_alta(self):
        """Reactiva una boleta dada de baja"""
        self.activo = True
        self.fecha_baja = None
        # También dar de alta todos los archivos asociados
        for archivo in self.archivos:
            archivo.dar_de_alta()
    
    def to_dict(self):
        """Convierte el objeto a diccionario para JSON"""
        return {
            'id': self.id,
            'nombre_boleta': self.nombre_boleta,
            'fecha_emision': self.fecha_emision.isoformat() if self.fecha_emision else None,
            'cliente_ruc_id': self.cliente_ruc_id,
            'cliente_ruc': self.cliente.ruc if self.cliente else None,
            'razon_social': self.cliente.razon_social if self.cliente else None,
            'tipo_documento': self.tipo_documento,
            'activo': self.activo,
            'fecha_subida': self.fecha_subida.isoformat() if self.fecha_subida else None,
            'fecha_baja': self.fecha_baja.isoformat() if self.fecha_baja else None,
            'archivos': [archivo.to_dict() for archivo in self.archivos]
        }
    
    def __repr__(self):
        estado = "Activo" if self.activo else "Inactivo"
        return f'<Boleta {self.nombre_boleta} - {self.fecha_emision} ({estado})>'
