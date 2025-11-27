# Dockerfile para ARM64 - Versión Optimizada y Corregida
FROM arm64v8/ubuntu:22.04

# Evitar prompts interactivos
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Variables de entorno
ENV FLASK_APP=app.py
ENV FLASK_ENV=production
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
ENV PATH="/opt/venv/bin:$PATH"

# Metadata
LABEL maintainer="tu-email@ejemplo.com"
LABEL description="Sistema de Gestión de Boletas - ARM64 Optimizado"
LABEL version="4.3"

# Instalar dependencias en capas separadas (más estable)
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3.11-venv \
    python3-pip \
    curl \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Dependencias de sistema esenciales (sin compiladores)
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Tesseract OCR
    tesseract-ocr \
    tesseract-ocr-spa \
    tesseract-ocr-eng \
    # Procesamiento PDF
    poppler-utils \
    # Librerías de imágenes
    libjpeg-turbo8 \
    libpng16-16 \
    libtiff5 \
    libwebp7 \
    # XML
    libxml2 \
    libxslt1.1 \
    # MySQL
    default-mysql-client \
    # Utilidades
    unrar-free \
    p7zip-full \
    file \
    && rm -rf /var/lib/apt/lists/*

# Crear usuario de aplicación
RUN useradd -m -u 1000 -s /bin/bash boletas

# Crear directorios
RUN mkdir -p /app/storage /app/temp /app/logs \
    && chown -R boletas:boletas /app

# Crear virtual environment
RUN python3.11 -m venv /opt/venv

# Configurar trabajo y usuario
WORKDIR /app
USER boletas

# Copiar requirements primero (para cache)
COPY --chown=boletas:boletas requirements.txt .

# Instalar dependencias Python (sin compilación desde source)
RUN /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir --only-binary=all -r requirements.txt

# Copiar aplicación
COPY --chown=boletas:boletas . .

# Health check simplificado
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Exponer puerto
EXPOSE 8000

# Comando de inicio
CMD ["gunicorn", "-c", "gunicorn_config.py", "app:app"]