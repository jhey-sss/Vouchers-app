import os
import shutil
import zipfile
import rarfile
import tempfile
from datetime import date
from typing import List
import logging
from flask import current_app

logger = logging.getLogger(__name__)

class FileStorageService:
    """
    Servicio para manejar el almacenamiento físico de archivos
    
    Este servicio se encarga de:
    1. Crear la estructura de directorios RUC/año/mes/día/
    2. Mover archivos de carpetas temporales a su ubicación final
    3. Extraer archivos comprimidos (ZIP, RAR)
    4. Asegurar que no se sobrescriban archivos existentes
    """
    
    def __init__(self, base_path: str):
        """
        Inicializar el servicio con la ruta base de almacenamiento
        
        Parámetros:
        - base_path: Ruta donde se almacenarán todos los archivos
        """
        self.base_path = base_path
        self.ensure_base_directory()
    
    def ensure_base_directory(self):
        """
        Asegura que el directorio base exista, si no lo crea
        """
        os.makedirs(self.base_path, exist_ok=True)
        
        # También crear directorio temporal si está configurado
        temp_path = current_app.config.get('TEMP_UPLOAD_PATH')
        if temp_path:
            os.makedirs(temp_path, exist_ok=True)
    
    def create_directory_structure(self, ruc: str, fecha_emision: date) -> str:
        """
        Crea la estructura de directorios: BASE/RUC/año/mes/día/
        
        Parámetros:
        - ruc: RUC del cliente (11 dígitos)
        - fecha_emision: Fecha de emisión del documento
        
        Retorna:
        - Ruta completa del directorio creado
        
        Ejemplo:
        - RUC: 20123456789, fecha: 2024-02-15
        - Resultado: /storage/20123456789/2024/02/15/
        """
        # Extraer componentes de la fecha
        year = str(fecha_emision.year)        # "2024"
        month = f"{fecha_emision.month:02d}"  # "02" (con cero a la izquierda)
        day = f"{fecha_emision.day:02d}"      # "15" (con cero a la izquierda)
        
        # Construir la ruta completa
        directory_path = os.path.join(self.base_path, ruc, year, month, day)
        
        # Crear todos los directorios si no existen
        os.makedirs(directory_path, exist_ok=True)
        
        logger.info(f"Directorio creado/verificado: {directory_path}")
        return directory_path
    
    def move_file_to_final_location(self, temp_file_path: str, final_directory: str, filename: str) -> str:
        """
        Mueve un archivo de la ubicación temporal a su ubicación final
        Si el archivo ya existe, le agrega un sufijo numérico
        
        Parámetros:
        - temp_file_path: Ruta actual del archivo (temporal)
        - final_directory: Directorio de destino
        - filename: Nombre del archivo
        
        Retorna:
        - Ruta completa final del archivo
        """
        final_path = os.path.join(final_directory, filename)
        
        # Si ya existe un archivo con el mismo nombre, agregar sufijo
        counter = 1
        original_final_path = final_path
        while os.path.exists(final_path):
            # Separar nombre y extensión
            name, ext = os.path.splitext(original_final_path)
            # Crear nuevo nombre con sufijo
            final_path = f"{name}_{counter}{ext}"
            counter += 1
        
        # Mover el archivo
        shutil.move(temp_file_path, final_path)
        logger.info(f"Archivo movido: {temp_file_path} -> {final_path}")
        
        return final_path
    
    def extract_compressed_file(self, file_path: str, extract_to: str) -> List[str]:
        """
        Extrae archivos comprimidos (ZIP, RAR) y retorna la lista de archivos extraídos
        
        Parámetros:
        - file_path: Ruta al archivo comprimido
        - extract_to: Directorio donde extraer
        
        Retorna:
        - Lista de rutas de archivos extraídos
        """
        extracted_files = []
        
        try:
            if file_path.lower().endswith('.zip'):
                # Extraer archivo ZIP
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_to)
                    # Crear lista de archivos extraídos
                    extracted_files = [
                        os.path.join(extract_to, name) 
                        for name in zip_ref.namelist()
                        if not name.endswith('/')  # Excluir directorios
                    ]
                    
            elif file_path.lower().endswith('.rar'):
                # Extraer archivo RAR
                with rarfile.RarFile(file_path, 'r') as rar_ref:
                    rar_ref.extractall(extract_to)
                    # Crear lista de archivos extraídos
                    extracted_files = [
                        os.path.join(extract_to, name) 
                        for name in rar_ref.namelist()
                        if not name.endswith('/')  # Excluir directorios
                    ]
                    
        except Exception as e:
            logger.error(f"Error extrayendo archivo comprimido {file_path}: {str(e)}")
        
        # Filtrar solo archivos que realmente existen
        extracted_files = [f for f in extracted_files if os.path.isfile(f)]
        
        logger.info(f"Extraídos {len(extracted_files)} archivos de {file_path}")
        return extracted_files