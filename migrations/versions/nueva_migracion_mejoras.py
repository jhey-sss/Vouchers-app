"""
Migración para agregar campos de control de baja/alta y tipo de RUC

Revision ID: nueva_migracion_mejoras
Revises: 130fb8e2a2aa
Create Date: 2024-11-24

Agrega:
- Campo 'tipo_ruc' en ClientRUC
- Campo 'activo' en ClientRUC, Boleta y Archivo
- Campo 'fecha_baja' en ClientRUC, Boleta y Archivo
- Campo 'tipo_documento' en Boleta
- Campo 'categoria_archivo' en Archivo
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers
revision = 'nueva_migracion_mejoras'
down_revision = '130fb8e2a2aa'
branch_labels = None
depends_on = None

def upgrade():
    # ### Cambios en tabla client_ruc ###
    with op.batch_alter_table('client_ruc', schema=None) as batch_op:
        # Agregar campo tipo_ruc
        batch_op.add_column(sa.Column('tipo_ruc', sa.String(length=10), nullable=True))
        # Agregar campo activo
        batch_op.add_column(sa.Column('activo', sa.Boolean(), nullable=False, server_default='1'))
        # Agregar campo fecha_baja
        batch_op.add_column(sa.Column('fecha_baja', sa.DateTime(), nullable=True))
        # Crear índices
        batch_op.create_index('ix_client_ruc_tipo_ruc', ['tipo_ruc'], unique=False)
        batch_op.create_index('ix_client_ruc_activo', ['activo'], unique=False)
    
    # Actualizar tipo_ruc basado en los primeros 2 dígitos del RUC
    op.execute("""
        UPDATE client_ruc 
        SET tipo_ruc = CASE 
            WHEN SUBSTRING(ruc, 1, 2) = '10' THEN 'RUC10'
            WHEN SUBSTRING(ruc, 1, 2) = '20' THEN 'RUC20'
            ELSE 'RUC20'
        END
    """)
    
    # Hacer tipo_ruc NOT NULL después de actualizar
    with op.batch_alter_table('client_ruc', schema=None) as batch_op:
        batch_op.alter_column('tipo_ruc', nullable=False)
    
    # ### Cambios en tabla boleta ###
    with op.batch_alter_table('boleta', schema=None) as batch_op:
        # Agregar campo tipo_documento
        batch_op.add_column(sa.Column('tipo_documento', sa.String(length=10), nullable=True))
        # Agregar campo activo
        batch_op.add_column(sa.Column('activo', sa.Boolean(), nullable=False, server_default='1'))
        # Agregar campo fecha_baja
        batch_op.add_column(sa.Column('fecha_baja', sa.DateTime(), nullable=True))
        # Crear índices
        batch_op.create_index('ix_boleta_tipo_documento', ['tipo_documento'], unique=False)
        batch_op.create_index('ix_boleta_activo', ['activo'], unique=False)
    
    # ### Cambios en tabla archivo ###
    with op.batch_alter_table('archivo', schema=None) as batch_op:
        # Agregar campo categoria_archivo
        batch_op.add_column(sa.Column('categoria_archivo', sa.String(length=20), nullable=True))
        # Agregar campo activo
        batch_op.add_column(sa.Column('activo', sa.Boolean(), nullable=False, server_default='1'))
        # Agregar campo fecha_baja
        batch_op.add_column(sa.Column('fecha_baja', sa.DateTime(), nullable=True))
        # Crear índices
        batch_op.create_index('ix_archivo_categoria_archivo', ['categoria_archivo'], unique=False)
        batch_op.create_index('ix_archivo_activo', ['activo'], unique=False)
    
    # Actualizar categoría de archivo basado en tipo_archivo
    op.execute("""
        UPDATE archivo 
        SET categoria_archivo = CASE 
            WHEN tipo_archivo IN ('.pdf', '.xml', '.cdr') THEN 'documento'
            WHEN tipo_archivo IN ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif', '.webp') THEN 'imagen'
            WHEN tipo_archivo IN ('.zip', '.rar', '.7z') THEN 'comprimido'
            ELSE 'documento'
        END
    """)
    
    # Hacer categoria_archivo NOT NULL después de actualizar
    with op.batch_alter_table('archivo', schema=None) as batch_op:
        batch_op.alter_column('categoria_archivo', nullable=False)

def downgrade():
    # ### Revertir cambios en tabla archivo ###
    with op.batch_alter_table('archivo', schema=None) as batch_op:
        batch_op.drop_index('ix_archivo_activo')
        batch_op.drop_index('ix_archivo_categoria_archivo')
        batch_op.drop_column('fecha_baja')
        batch_op.drop_column('activo')
        batch_op.drop_column('categoria_archivo')
    
    # ### Revertir cambios en tabla boleta ###
    with op.batch_alter_table('boleta', schema=None) as batch_op:
        batch_op.drop_index('ix_boleta_activo')
        batch_op.drop_index('ix_boleta_tipo_documento')
        batch_op.drop_column('fecha_baja')
        batch_op.drop_column('activo')
        batch_op.drop_column('tipo_documento')
    
    # ### Revertir cambios en tabla client_ruc ###
    with op.batch_alter_table('client_ruc', schema=None) as batch_op:
        batch_op.drop_index('ix_client_ruc_activo')
        batch_op.drop_index('ix_client_ruc_tipo_ruc')
        batch_op.drop_column('fecha_baja')
        batch_op.drop_column('activo')
        batch_op.drop_column('tipo_ruc')
