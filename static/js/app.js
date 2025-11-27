/**
 * Funciones globales de JavaScript para la aplicación
 * Incluye utilidades comunes, manejo de alertas y configuración de Axios
 */

// Configuración global de Axios
axios.defaults.timeout = 30000; // 30 segundos de timeout
// No fijar globalmente `Content-Type` ya que puede interferir con
// peticiones `FormData` (multipart). Establecer Content-Type por
// petición cuando sea necesario.

// Interceptor para manejar errores globalmente
// MEJORA: Interceptor más completo
axios.interceptors.response.use(
    response => response,
    error => {
        console.error('Error en petición:', error);
        
        // No mostrar alertas para cancelaciones intencionales
        if (axios.isCancel(error)) {
            return Promise.reject(error);
        }
        
        if (error.code === 'NETWORK_ERROR' || !error.response) {
            showAlert('Error de conexión. Verifica tu conexión a internet.', 'danger');
        } else if (error.response.status >= 500) {
            showAlert('Error interno del servidor. Inténtalo más tarde.', 'danger');
        } else if (error.response.status === 401) {
            showAlert('Sesión expirada. Por favor, inicia sesión nuevamente.', 'warning');
            // Opcional: redirigir al login
            // window.location.href = '/login';
        } else if (error.response.status === 403) {
            showAlert('No tienes permisos para realizar esta acción.', 'warning');
        } else if (error.response.status === 404) {
            showAlert('Recurso no encontrado.', 'warning');
        }
        
        return Promise.reject(error);
    }
);

/**
 * Muestra una alerta temporal en la parte superior de la página
 * @param {string} message - Mensaje a mostrar
 * @param {string} type - Tipo de alerta (success, warning, danger, info)
 * @param {number} duration - Duración en milisegundos (por defecto 5000)
 */
function showAlert(message, type = 'info', duration = 5000) {
    const alertContainer = document.getElementById('alertContainer');
    if (!alertContainer) {
        console.warn('Container de alertas no encontrado');
        return;
    }
    
    // Crear ID único para la alerta
    const alertId = 'alert_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    
    // Iconos para cada tipo de alerta
    const icons = {
        success: 'fas fa-check-circle',
        warning: 'fas fa-exclamation-triangle',
        danger: 'fas fa-times-circle',
        info: 'fas fa-info-circle'
    };
    
    // Crear elemento de alerta
    const alertElement = document.createElement('div');
    alertElement.id = alertId;
    alertElement.className = `alert alert-${type} alert-dismissible fade show`;
    alertElement.innerHTML = `
        <i class="${icons[type] || icons.info} me-2"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // Agregar alerta al container
    alertContainer.appendChild(alertElement);
    
    // Auto-eliminar después de la duración especificada
    if (duration > 0) {
        setTimeout(() => {
            const alertToRemove = document.getElementById(alertId);
            if (alertToRemove) {
                // Usar Bootstrap para cerrar la alerta con animación
                const bsAlert = new bootstrap.Alert(alertToRemove);
                bsAlert.close();
            }
        }, duration);
    }
}

/**
 * Formatea un tamaño de archivo en bytes a formato legible
 * @param {number} bytes - Tamaño en bytes
 * @returns {string} Tamaño formateado
 */

// MEJORA: formatFileSize más eficiente
function formatFileSize(bytes) {
    if (typeof bytes !== 'number' || bytes < 0) return '0 Bytes';
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    // Evitar índices fuera de rango
    const index = Math.min(i, sizes.length - 1);
    return parseFloat((bytes / Math.pow(k, index)).toFixed(2)) + ' ' + sizes[index];
}

// MEJORA: Manejo de fechas más robusto
function formatDate(isoDate) {
    if (!isoDate) return 'Fecha inválida';
    
    try {
        const date = new Date(isoDate);
        // Validar que la fecha sea válida
        if (isNaN(date.getTime())) return 'Fecha inválida';
        
        return date.toLocaleDateString('es-PE', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    } catch (error) {
        console.error('Error formateando fecha:', error);
        return 'Fecha inválida';
    }
}

// MEJORA: Validación de email mejorada
function validateEmail(email) {
    if (typeof email !== 'string') return false;
    
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email.trim());
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

/**
 * Formatea una fecha ISO a formato local
 * @param {string} isoDate - Fecha en formato ISO
 * @returns {string} Fecha formateada
 */
function formatDate(isoDate) {
    try {
        const date = new Date(isoDate);
        return date.toLocaleDateString('es-PE', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    } catch (error) {
        return 'Fecha inválida';
    }
}

/**
 * Formatea una fecha y hora ISO a formato local
 * @param {string} isoDateTime - Fecha y hora en formato ISO
 * @returns {string} Fecha y hora formateadas
 */
function formatDateTime(isoDateTime) {
    try {
        const date = new Date(isoDateTime);
        return date.toLocaleString('es-PE', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    } catch (error) {
        return 'Fecha inválida';
    }
}

/**
 * Obtiene el icono apropiado para un tipo de archivo
 * @param {string} filename - Nombre del archivo
 * @returns {string} Clase CSS del icono
 */
function getFileIcon(filename) {
    if (!filename) return 'fas fa-file';
    
    const extension = filename.split('.').pop().toLowerCase();
    const icons = {
        'pdf': 'fas fa-file-pdf text-danger',
        'xml': 'fas fa-file-code text-warning',
        'cdr': 'fas fa-file text-secondary',
        'zip': 'fas fa-file-archive text-info',
        'rar': 'fas fa-file-archive text-primary',
        'doc': 'fas fa-file-word text-primary',
        'docx': 'fas fa-file-word text-primary',
        'xls': 'fas fa-file-excel text-success',
        'xlsx': 'fas fa-file-excel text-success',
        'txt': 'fas fa-file-alt text-muted',
        'jpg': 'fas fa-file-image text-warning',
        'jpeg': 'fas fa-file-image text-warning',
        'png': 'fas fa-file-image text-warning',
        'gif': 'fas fa-file-image text-warning'
    };
    
    return icons[extension] || 'fas fa-file';
}

/**
 * Valida un RUC peruano
 * @param {string} ruc - RUC a validar
 * @returns {boolean} True si es válido
 */
function validateRUC(ruc) {
    if (!ruc) return false;
    
    // Limpiar el RUC
    const cleanRUC = ruc.toString().trim();
    
    // Debe tener exactamente 11 dígitos
    if (!/^\d{11}$/.test(cleanRUC)) return false;
    
    // RUCs que empiezan con 00 no son válidos
    if (cleanRUC.startsWith('00')) return false;
    
    return true;
}

/**
 * Debounce para funciones que se ejecutan frecuentemente
 * @param {Function} func - Función a ejecutar
 * @param {number} wait - Tiempo de espera en milisegundos
 * @returns {Function} Función debounced
 */
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Escapa caracteres HTML para prevenir XSS
 * @param {string} text - Texto a escapar
 * @returns {string} Texto escapado
 */
function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    
    return text.replace(/[&<>"']/g, m => map[m]);
}

/**
 * Copia texto al portapapeles
 * @param {string} text - Texto a copiar
 */
async function copyToClipboard(text) {
    try {
        if (navigator.clipboard) {
            await navigator.clipboard.writeText(text);
            showAlert('Texto copiado al portapapeles', 'success', 2000);
        } else {
            // Fallback para navegadores antiguos
            const textArea = document.createElement('textarea');
            textArea.value = text;
            document.body.appendChild(textArea);
            textArea.focus();
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            showAlert('Texto copiado al portapapeles', 'success', 2000);
        }
    } catch (error) {
        console.error('Error copiando al portapapeles:', error);
        showAlert('Error copiando texto', 'warning');
    }
}

/**
 * Genera un color hexadecimal aleatorio
 * @returns {string} Color hexadecimal
 */
function getRandomColor() {
    const letters = '0123456789ABCDEF';
    let color = '#';
    for (let i = 0; i < 6; i++) {
        color += letters[Math.floor(Math.random() * 16)];
    }
    return color;
}

/**
 * Convierte un valor a formato de moneda peruana
 * @param {number} amount - Monto a formatear
 * @returns {string} Monto formateado
 */
function formatCurrency(amount) {
    return new Intl.NumberFormat('es-PE', {
        style: 'currency',
        currency: 'PEN'
    }).format(amount);
}

/**
 * Valida una dirección de email
 * @param {string} email - Email a validar
 * @returns {boolean} True si es válido
 */
function validateEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

/**
/**
 * Trunca un texto a una longitud específica
 * @param {string} text - Texto a truncar
 * @param {number} length - Longitud máxima
 * @returns {string} Texto truncado
 */
function truncateText(text, length = 50) {
    if (!text) return '';
    if (text.length <= length) return text;
    return text.substring(0, length) + '...';
}

function displayResults(data) {
    const resultsDiv = document.getElementById('results');
    
    if (!data.details) return;
    
    let resultsHTML = `
        <div class="card">
            <div class="card-header bg-secondary text-white">
                <h5 class="mb-0">
                    <i class="fas fa-list-check me-2"></i>
                    Resultados del Procesamiento
                </h5>
            </div>
            <div class="card-body">
    `;
    
    // Archivos exitosos
    if (data.details.success && data.details.success.length > 0) {
        resultsHTML += `
            <div class="mb-3">
                <h6 class="text-success">
                    <i class="fas fa-check-circle me-2"></i>
                    Archivos procesados exitosamente (${data.details.success.length})
                </h6>
                <div class="list-group">
        `;
        
        data.details.success.forEach(file => {
            resultsHTML += `
                <div class="list-group-item">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <strong>${file.filename}</strong><br>
                            <small class="text-muted">
                                RUC: ${file.ruc} | Fecha: ${file.fecha_emision}
                            </small>
                        </div>
                        <span class="badge bg-success">Exitoso</span>
                    </div>
                </div>
            `;
        });
        
        resultsHTML += '</div></div>';
    }
    
    // Errores
    if (data.details.errors && data.details.errors.length > 0) {
        resultsHTML += `
            <div class="mb-3">
                <h6 class="text-danger">
                    <i class="fas fa-exclamation-circle me-2"></i>
                    Errores encontrados (${data.details.errors.length})
                </h6>
                <div class="list-group">
        `;
        
        data.details.errors.forEach(error => {
            resultsHTML += `
                <div class="list-group-item list-group-item-danger">
                    <small>${error}</small>
                </div>
            `;
        });
        
        resultsHTML += '</div></div>';
    }
    
    resultsHTML += '</div></div>';
    resultsDiv.innerHTML = resultsHTML;
}
