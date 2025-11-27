from app import db
from datetime import datetime

class RegistroSubida(db.Model):
    """
    Modelo opcional para auditoría de subidas
    Registra quién y cuándo subió cada archivo
    
    Atributos:
    - id: Identificador único
    - archivo_id: Referencia al archivo (llave foránea)
    - usuario: Nombre del usuario (por ahora 'sistema')
    - ip_origen: Dirección IP desde donde se subió
    - fecha_registro: Timestamp del registro
    """
    __tablename__ = 'registro_subida'
    
    # Campos de la tabla
    id = db.Column(db.Integer, primary_key=True)
    archivo_id = db.Column(db.Integer, db.ForeignKey('archivo.id'), nullable=False)
    usuario = db.Column(db.String(100), default='sistema')
    ip_origen = db.Column(db.String(45))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relación con archivo
    archivo = db.relationship('Archivo', backref='registros_subida')
    
    def to_dict(self):
        """Convierte el objeto a diccionario para JSON"""
        return {
            'id': self.id,
            'archivo_id': self.archivo_id,
            'usuario': self.usuario,
            'ip_origen': self.ip_origen,
            'fecha_registro': self.fecha_registro.isoformat()
        }
    
    def __repr__(self):
        return f'<RegistroSubida {self.usuario} - {self.fecha_registro}>'