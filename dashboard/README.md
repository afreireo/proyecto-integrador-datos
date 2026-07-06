# Servidor Web y Dashboard (`dashboard/`)

Este módulo proporciona el servidor de aplicaciones web del sistema **ML Phishing Control**, la interfaz de usuario de auditoría y las APIs de administración y monitoreo.

---

## ⚙️ Componentes Principales

1. **Servidor FastAPI (`app.py`)**:
   * Expone la interfaz gráfica del dashboard en la ruta raíz (`/`).
   * Ofrece el endpoint REST `/predict` para la clasificación remota de correos por parte de otras aplicaciones.
   * Proporciona APIs de monitoreo en tiempo real (`/api/stats`, `/api/history`, `/api/logs`, `/api/health`).
   * Expone APIs de administración de configuración de servicios (`/api/config`, `/api/config/active`) y gestión de buzones (`/api/users`).

2. **Acceso a Base de Datos (`db_helper.py`)**:
   * Implementa consultas y comandos **SQL puros** utilizando la librería integrada `sqlite3` de Python (sin ORMs, en cumplimiento de los lineamientos del proyecto).
   * Administra la inicialización y el sembrado de datos en la base de datosSQLite compartida `data/phishing_control.db`.

3. **Interfaz de Usuario (`templates/index.html`)**:
   * Panel visual (Dashboard) responsivo e interactivo implementado en HTML5 y JavaScript.
   * Proporciona widgets para ver métricas globales de efectividad, la distribución del tráfico analizado, registros de auditoría de amenazas, bitácoras de logs, y el panel de configuración de red e IMAP.

---

## 📂 Archivos del Componente

* [`app.py`](file:///home/user/Workspace/proyecto-integrador-datos/dashboard/app.py): Archivo principal del servidor web FastAPI y definición de endpoints.
* [`db_helper.py`](file:///home/user/Workspace/proyecto-integrador-datos/dashboard/db_helper.py): Helper de administración y acceso directo SQL a la base de datos.
* [`templates/index.html`](file:///home/user/Workspace/proyecto-integrador-datos/dashboard/templates/index.html): Código de la interfaz de usuario web del dashboard.
