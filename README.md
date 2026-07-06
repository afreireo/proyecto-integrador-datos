# ML Phishing Control (Ciencia de Datos e Inteligencia Artificial)

**ML Phishing Control** es un sistema inteligente en Python diseñado para monitorear buzones de correo de forma pasiva mediante conexiones IMAP concurrentes, detectar intentos de phishing en español mediante un clasificador de Machine Learning entrenado desde cero (NLP), y mitigar el riesgo inyectando banners de advertencia de seguridad en tiempo real.

---

## 🏗️ Arquitectura General Unificada

El proyecto está diseñado bajo un modelo Python-Centric y se compone de hilos concurrentes que comparten recursos de forma limpia:

```mermaid
graph TD
    subgraph Servidor local
        FastAPI[Servidor FastAPI: dashboard.app]
        DB[(SQLite: data/phishing_control.db)]
        Engine[Motor ML: motor-ml.engine]
        Workers[Orquestador IMAP: imap_worker]
    end
    
    subgraph Servidor de Correo
        Zimbra[Zimbra / Docker-Mailserver]
    end

    Workers -->|Monitoreo IMAP SSL| Zimbra
    Workers -->|Consulta Score| Engine
    Workers -->|Inyección Banner IMAP APPEND| Zimbra
    FastAPI -->|Lectura/Escritura| DB
    Workers -->|Actualiza Status / Logs| DB
    Engine -->|Carga de Modelos .joblib| Engine
```

* **Capa de Presentación e Inferencia (FastAPI)**: Servidor web en Python que expone el dashboard interactivo de auditoría y configuración en el puerto `8182` y un endpoint de predicción `/predict`.
* **Capa de Interconexión**: Orquestador en segundo plano que levanta hilos por cada cuenta de correo para realizar consultas IMAP SSL periódicas sobre servidores Zimbra o Docker-Mailserver de forma pasiva.
* **Capa de Datos**: Una base de datos SQLite compartida (`data/phishing_control.db`) que almacena la configuración de red, logs, estadísticas de auditoría y buzones activos, interactuando mediante SQL puro (sin ORMs).
* **Capa de IA (ML Engine)**: Vectorización TF-IDF con un clasificador SVM (SVC) lineal para determinar la probabilidad de phishing del asunto y cuerpo de los correos.

---

## 📂 Módulos del Proyecto

El proyecto está organizado de manera modular en las siguientes carpetas:

1. **[`curaduria/`](file:///home/user/Workspace/proyecto-integrador-datos/curaduria)**: Contiene el dataset consolidado en español y scripts de ingeniería de características NLP, entrenamiento, validación y comparación de modelos (Random Forest vs SVM).
2. **[`dashboard/`](file:///home/user/Workspace/proyecto-integrador-datos/dashboard)**: Aloja el servidor web FastAPI, APIs REST, conexión directa SQL y la interfaz del panel web.
3. **[`data/`](file:///home/user/Workspace/proyecto-integrador-datos/data)**: Almacena el esquema de inicialización SQL (`init.sql`) y la base de datos de producción (`phishing_control.db`).
4. **[`interconexion-zimbra/`](file:///home/user/Workspace/proyecto-integrador-datos/interconexion-zimbra)**: Define los trabajadores concurrentes IMAP que interactúan con el servidor de correos remoto y un simulador de tráfico.
5. **[`motor-ml/`](file:///home/user/Workspace/proyecto-integrador-datos/motor-ml)**: Contiene los serializados del modelo entrenado y los scripts de limpieza y predicción en producción.

---

## 🚀 Cómo Iniciar el Proyecto

### 1. Requisitos Previos
Asegúrate de contar con las dependencias instaladas dentro del entorno virtual del proyecto. Puedes activarlo o utilizar el intérprete directamente:
```bash
source motor-ml/.venv/bin/activate
pip install -r requirements.txt
```

### 2. Configurar Variables de Entorno
Ajusta la IP de tu servidor de correos y los parámetros del sistema en el archivo [`.env`](file:///home/user/Workspace/proyecto-integrador-datos/.env):
```ini
ZIMBRA_HOST="192.168.1.20:993"
ZIMBRA_MASTER_USER="admin"
ZIMBRA_MASTER_PASS="admin123"
SIMULATE=False
```

### 3. Entrenar el Modelo
Para generar el modelo clasificador SVM de producción y actualizar las estadísticas en la base de datos:
```bash
python3 curaduria/train.py
```

### 4. Lanzar el Servidor y Monitoreo
Ejecuta el script principal en la raíz para arrancar el servidor FastAPI en el puerto `8182` e iniciar el orquestador de hilos IMAP en segundo plano:
```bash
python3 iniciar.py
```
Accede al panel desde tu navegador en: `http://localhost:8182`
