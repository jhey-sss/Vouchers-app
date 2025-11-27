"""
Modelo de base de datos para ClientRUC
Representa clientes identificados por RUC (Registro Único de Contribuyentes)
"""

from app import db
from app.utils.timezone_utils import get_peru_now

class ClientRUC(db.Model):
    """
    Modelo para clientes identificados por RUC
    Soporta tanto RUC10 (personas naturales) como RUC20 (personas jurídicas)
    """
    
    __tablename__ = 'client_ruc'
    
    # Constantes para tipos de RUC
    TIPO_RUC10 = 'RUC10'  # Persona Natural
    TIPO_RUC20 = 'RUC20'  # Persona Jurídica
    
    # Campos principales
    id = db.Column(db.Integer, primary_key=True)
    ruc = db.Column(db.String(11), unique=True, nullable=False, index=True)
    razon_social = db.Column(db.String(255), nullable=False)
    tipo_ruc = db.Column(db.String(10), default=TIPO_RUC20)
    
    # Control de estado
    activo = db.Column(db.Boolean, default=True, index=True)
    fecha_creacion = db.Column(db.DateTime, default=get_peru_now, nullable=False)
    fecha_baja = db.Column(db.DateTime, nullable=True)
    
    # Relaciones
    boletas = db.relationship('Boleta', backref='cliente', lazy='dynamic', cascade='all, delete-orphan')
    
    def __init__(self, ruc, razon_social, tipo_ruc=None):
        """
        Inicializar cliente
        
        Args:
            ruc: RUC de 11 dígitos
            razon_social: Nombre o razón social del cliente
            tipo_ruc: Tipo de RUC (RUC10 o RUC20), se detecta automáticamente si no se proporciona
        """
        self.ruc = ruc
        self.razon_social = razon_social
        
        # Detectar tipo de RUC automáticamente si no se proporciona
        if tipo_ruc:
            self.tipo_ruc = tipo_ruc
        else:
            if ruc.startswith('10'):
                self.tipo_ruc = self.TIPO_RUC10
            elif ruc.startswith('20'):
                self.tipo_ruc = self.TIPO_RUC20
            else:
                self.tipo_ruc = self.TIPO_RUC20  # Por defecto RUC20
    
    def dar_de_baja(self):
        """Marca el cliente como dado de baja (soft delete)"""
        self.activo = False
        self.fecha_baja = get_peru_now()
    
    def dar_de_alta(self):
        """Reactiva un cliente que fue dado de baja"""
        self.activo = True
        self.fecha_baja = None
    
    def to_dict(self):
        """
        Convierte el cliente a diccionario para serialización JSON
        
        Returns:
            dict: Representación del cliente en formato JSON
        """
        return {
            'id': self.id,
            'ruc': self.ruc,
            'razon_social': self.razon_social,
            'tipo_ruc': self.tipo_ruc,
            'activo': self.activo,
            'fecha_creacion': self.fecha_creacion.isoformat() if self.fecha_creacion else None,
            'fecha_baja': self.fecha_baja.isoformat() if self.fecha_baja else None,
            'num_boletas': self.boletas.count() if self.boletas else 0
        }
    
    def __repr__(self):
        """Representación en string del cliente"""
        estado = "Activo" if self.activo else "Inactivo"
        return f'<ClientRUC {self.ruc}: {self.razon_social} [{estado}]>'