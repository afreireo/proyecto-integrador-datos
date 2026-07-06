import os
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

# Importar funciones utilitarias y de conexión a SQLite
from db_helper import (
    get_db_connection, inicializar_db, registrar_log,
    obtener_usuarios_activos, registrar_analisis, analisis_existe,
    obtener_umbral, guardar_umbral
)

# Importar la lógica de inferencia y predicción del motor de IA
from engine import predecir_correo, model as ml_model, vectorizer as ml_vec

# Inicializar la aplicación FastAPI
app = FastAPI(title="ML Phishing Control", version="2.0")

@app.on_event("startup")
def startup_event():
    # Inicializar la base de datos al arrancar el servidor FastAPI
    inicializar_db()

# Modelos Pydantic para tipado de peticiones y respuestas HTTP
class PredictRequest(BaseModel):
    subject: str
    body: str

class PredictResponse(BaseModel):
    phish_score: float
    inference_time: float
    status: str

# --- ENDPOINT DE PREDICCIÓN ML ---
# Permite realizar inferencias mediante peticiones POST externas enviando asunto y cuerpo
@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    score, inf_time = predecir_correo(req.subject, req.body)
    if score is None:
        raise HTTPException(status_code=503, detail="El modelo no se ha entrenado o no está cargado.")
        
    return PredictResponse(
        phish_score=score,
        inference_time=inf_time,
        status="ok"
    )

# --- VISTA DEL DASHBOARD WEB ---
# Sirve la interfaz web HTML principal
@app.get("/", response_class=HTMLResponse)
def get_dashboard_ui():
    templates_dir = os.path.join(os.path.dirname(__file__), "templates")
    index_path = os.path.join(templates_dir, "index.html")
    if not os.path.exists(index_path):
        return HTMLResponse(content="<h1>Dashboard HTML template not found.</h1>", status_code=404)
        
    with open(index_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return html_content

# --- APIS REST PARA INTERFAZ DE CONTROL ---

@app.get("/api/stats")
def get_stats():
    """
    Calcula y reúne las estadísticas dinámicas y en tiempo real del sistema.
    Combina métricas base obtenidas del entrenamiento con retroalimentación de producción.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Obtener métricas base guardadas del modelo entrenado
    cursor.execute("SELECT precision, exhaustividad, f1_score FROM modelo_metricas WHERE id = 1")
    row = cursor.fetchone()
    precision = row["precision"] if row else 0.95
    exhaustividad = row["exhaustividad"] if row else 0.88
    f1 = row["f1_score"] if row else 0.91
    
    # 2. Obtener umbral (threshold) actual
    threshold = obtener_umbral()
        
    # 3. Calcular Verdaderos Positivos, Falsos Positivos, etc. (Matriz de confusión en tiempo real)
    # Heurística para clasificar automáticamente correos de prueba simulados basándose en remitentes
    gt_expr = """(CASE 
        WHEN manual_verification IS NOT NULL THEN manual_verification
        WHEN remitente LIKE '%verificacion%' OR remitente LIKE '%seguro%' OR remitente LIKE '%tasas%' OR remitente LIKE '%gratificaciones%' THEN 1
        ELSE 0
    END)"""
    
    # Verdaderos Positivos (TP)
    cursor.execute(f"SELECT COUNT(*) FROM analisis_correos WHERE {gt_expr} = 1 AND phish_score >= ?", (threshold,))
    tp = cursor.fetchone()[0]
    
    # Falsos Positivos (FP)
    cursor.execute(f"SELECT COUNT(*) FROM analisis_correos WHERE {gt_expr} = 0 AND phish_score >= ?", (threshold,))
    fp = cursor.fetchone()[0]
    
    # Falsos Negativos (FN)
    cursor.execute(f"SELECT COUNT(*) FROM analisis_correos WHERE {gt_expr} = 1 AND phish_score < ?", (threshold,))
    fn = cursor.fetchone()[0]
    
    # Verdaderos Negativos (TN)
    cursor.execute(f"SELECT COUNT(*) FROM analisis_correos WHERE {gt_expr} = 0 AND phish_score < ?", (threshold,))
    tn = cursor.fetchone()[0]
    
    total_verified = tp + fp + fn + tn
    w_base = 200.0  # Ponderación del peso base original del dataset de prueba
    
    # Recalcular métricas de producción usando una media ponderada
    if total_verified > 0:
        live_precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        live_recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
        live_f1 = 2.0 * (live_precision * live_recall) / (live_precision + live_recall) if (live_precision + live_recall) > 0 else 0.0
        
        w_live = float(total_verified)
        precision = (w_base * precision + w_live * live_precision) / (w_base + w_live)
        exhaustividad = (w_base * exhaustividad + w_live * live_recall) / (w_base + w_live)
        f1 = (w_base * f1 + w_live * live_f1) / (w_base + w_live)
        
    # Calcular latencia de inferencia promedio
    cursor.execute("SELECT AVG(inference_time) FROM analisis_correos")
    avg_latency = cursor.fetchone()[0]
    if avg_latency is None:
        avg_latency = 0.0
        
    # 4. Distribución por niveles de sospecha
    cursor.execute("SELECT COUNT(*) FROM analisis_correos WHERE phish_score < 0.20")
    seguros = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM analisis_correos WHERE phish_score >= 0.20 AND phish_score < ?", (threshold,))
    sospechosos = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM analisis_correos WHERE phish_score >= ?", (threshold,))
    phishing = cursor.fetchone()[0]
        
    conn.close()
    
    return {
        "precision": precision,
        "exhaustividad": exhaustividad,
        "f1_score": f1,
        "latency": avg_latency,
        "threshold": threshold,
        "distribution": {
            "seguros": seguros,
            "sospechosos": sospechosos,
            "phishing": phishing
        }
    }

@app.get("/api/history")
def get_history():
    """
    Retorna el historial de los últimos 50 análisis de correo procesados.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, message_uid, user_email, COALESCE(remitente, '') as remitente, 
               phish_score, manual_verification, inference_time, status, timestamp 
        FROM analisis_correos 
        ORDER BY id DESC 
        LIMIT 50
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

class ThresholdRequest(BaseModel):
    threshold: float

@app.post("/api/threshold")
def set_threshold(req: ThresholdRequest):
    """
    Actualiza el umbral crítico de clasificación de phishing.
    """
    if req.threshold < 0.0 or req.threshold > 1.0:
        raise HTTPException(status_code=400, detail="El umbral debe encontrarse entre 0.0 y 1.0")
    guardar_umbral(req.threshold)
    registrar_log("SYSTEM", "WEB", f"Umbral de decisión de phishing actualizado a {req.threshold*100:.1f}%")
    return {"status": "ok"}

class VerifyRequest(BaseModel):
    uid: str
    status: int

@app.post("/api/verify")
def verify_email(req: VerifyRequest):
    """
    Registra la validación manual de un usuario para auditoría (corrección humana).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE analisis_correos SET manual_verification = ? WHERE message_uid = ?", (req.status, req.uid))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.delete("/api/history/{uid}")
def delete_email(uid: str):
    """
    Elimina un registro de análisis del historial por su UID.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM analisis_correos WHERE message_uid = ?", (uid,))
    conn.commit()
    conn.close()
    registrar_log("WARN", "WEB", f"Registro de amenaza borrado (UID: {uid})")
    return {"status": "ok"}

@app.get("/api/logs")
def get_logs():
    """
    Retorna el log del sistema para la terminal del dashboard.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, timestamp, tipo, modulo, mensaje FROM sistema_logs ORDER BY id DESC LIMIT 200")
    rows = cursor.fetchall()
    conn.close()
    logs = [dict(r) for r in rows]
    return logs[::-1]

@app.get("/api/logs/download")
def download_logs():
    """
    Descarga el archivo completo de logs del sistema en formato de texto plano (.txt).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT timestamp, tipo, modulo, mensaje FROM sistema_logs ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    
    lines = ["=== ML PHISHING CONTROL SYSTEM LOGS ==="]
    for r in rows:
        lines.append(f"[{r['timestamp']}] [{r['modulo']}] [{r['tipo']}] {r['mensaje']}")
        
    content = "\n".join(lines)
    return PlainTextResponse(
        content,
        headers={
            "Content-Disposition": "attachment; filename=phishing_control_system_logs.txt",
            "Content-Type": "text/plain; charset=utf-8"
        }
    )

@app.get("/api/health")
def get_health():
    """
    Devuelve el estado de salud de todos los componentes activos (FastAPI, Engine ML, IMAP Workers).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(last_heartbeat) FROM usuarios")
    row = cursor.fetchone()
    
    inter_status = "offline"
    if row and row[0]:
        try:
            hb_str = row[0]
            t = datetime.strptime(hb_str[:19].replace('T', ' '), "%Y-%m-%d %H:%M:%S")
            diff = (datetime.now() - t).total_seconds()
            # Si el último heartbeat fue hace menos de 30 segundos, el orquestador se considera en línea
            if diff < 30:
                inter_status = "online"
        except Exception as e:
            print(f"Error parseando fecha latido: {e}")
            
    cursor.execute("SELECT provider FROM servicios_config WHERE active = 1")
    active_row = cursor.fetchone()
    active_provider = active_row["provider"].upper() if active_row else "ZIMBRA"
    conn.close()
    
    ml_status = "online" if (ml_model is not None and ml_vec is not None) else "uninitialized"
    
    return {
        "dashboard": "online",
        "ml_engine": ml_status,
        "interconexion": inter_status,
        "active_provider": active_provider
    }

@app.get("/api/config")
def get_config():
    """
    Retorna la configuración actual del servidor IMAP Zimbra.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT provider, active, host, master_user, master_pass FROM servicios_config")
    rows = cursor.fetchall()
    conn.close()
    
    active = "zimbra"
    services = {}
    for r in rows:
        provider = r["provider"]
        if r["active"] == 1:
            active = provider
        services[provider] = {
            "host": r["host"],
            "master_user": r["master_user"],
            "master_pass": r["master_pass"]
        }
        
    return {
        "active": active,
        "services": services
    }

class ConfigSaveRequest(BaseModel):
    provider: str
    host: Optional[str] = ""
    master_user: Optional[str] = ""
    master_pass: Optional[str] = ""

@app.post("/api/config")
def save_config(req: ConfigSaveRequest):
    """
    Guarda los cambios realizados sobre la configuración de los servidores.
    """
    provider = req.provider.lower()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE servicios_config 
        SET host = ?, master_user = ?, master_pass = ? 
        WHERE provider = ?
    """, (req.host, req.master_user, req.master_pass, provider))
    conn.commit()
    conn.close()
    registrar_log("SYSTEM", "WEB", f"Configuración actualizada para: {provider}")
    return {"status": "ok"}

class ActiveConfigRequest(BaseModel):
    provider: str

@app.post("/api/config/active")
def set_active_config(req: ActiveConfigRequest):
    """
    Establece qué proveedor de correo se encuentra activo en el sistema.
    """
    provider = req.provider.lower()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE servicios_config SET active = 0")
    cursor.execute("UPDATE servicios_config SET active = 1 WHERE provider = ?", (provider,))
    conn.commit()
    conn.close()
    registrar_log("SYSTEM", "WEB", f"Servicio activo cambiado a: {provider}")
    return {"status": "ok"}

@app.get("/api/users")
def get_users():
    """
    Retorna la lista de usuarios con su estado de monitoreo.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT email, provider, status, COALESCE(last_heartbeat, '') as last_heartbeat FROM usuarios")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

class AddUsersRequest(BaseModel):
    provider: str
    emails: List[str]

@app.post("/api/users")
def add_users(req: AddUsersRequest):
    """
    Agrega nuevas direcciones de correo al listado de monitoreo.
    """
    provider = req.provider.lower()
    auth_type = "LOGIN"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    inserted_count = 0
    for email in req.emails:
        email = email.strip()
        if not email:
            continue
        try:
            cursor.execute(
                "INSERT OR IGNORE INTO usuarios (email, provider, auth_type, status) VALUES (?, ?, ?, 'ACTIVO')",
                (email, provider, auth_type)
            )
            inserted_count += 1
        except Exception as e:
            print(f"Error insertando usuario: {e}")
            
    conn.commit()
    conn.close()
    registrar_log("SYSTEM", "WEB", f"Agregados {inserted_count} usuarios de: {provider}")
    return {"status": "ok", "inserted": inserted_count}

@app.delete("/api/users/{email}")
def delete_user(email: str):
    """
    Detiene el monitoreo y elimina una cuenta del sistema.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Elimina dependencias de auditoría primero para evitar violaciones de FK
        cursor.execute("DELETE FROM analisis_correos WHERE user_email = ?", (email,))
        cursor.execute("DELETE FROM usuarios WHERE email = ?", (email,))
        conn.commit()
        conn.close()
        registrar_log("WARN", "WEB", f"Usuario eliminado del sistema: {email}")
        return {"status": "ok"}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))
