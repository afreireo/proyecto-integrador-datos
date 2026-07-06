import sqlite3
import os
import datetime
from typing import List, Dict, Any, Optional

# Definición de la ruta de la base de datos SQLite
DB_PATH = os.getenv("DB_PATH", "data/phishing_control.db")

# Ajuste automático de la ruta para que resuelva de forma relativa a la raíz
if not DB_PATH.startswith("/") and not DB_PATH.startswith("data/"):
    pass
else:
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    DB_PATH = os.path.join(base_dir, "data", "phishing_control.db")

# Crear el directorio del archivo de base de datos si no existe
db_dir = os.path.dirname(os.path.abspath(DB_PATH))
os.makedirs(db_dir, exist_ok=True)

def get_db_connection():
    """
    Establece una conexión SQLite.
    Usa timeout y configuración de tipo diccionario para facilitar lecturas limpias por clave.
    """
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn

def inicializar_db():
    """
    Crea las tablas y siembra las configuraciones predeterminadas si la base de datos está vacía.
    Habilita el modo WAL (Write-Ahead Logging) para soportar escrituras de múltiples hilos en paralelo.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Activar WAL mode para mejorar concurrencia de SQLite
    cursor.execute("PRAGMA journal_mode=WAL")
    
    # 1. Tabla de Usuarios (buzones a monitorear)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS usuarios (
        email TEXT PRIMARY KEY,
        provider TEXT DEFAULT 'zimbra',
        auth_type TEXT DEFAULT 'LOGIN',
        password TEXT,
        status TEXT DEFAULT 'ACTIVO',
        last_heartbeat DATETIME
    )
    """)
    
    # 2. Tabla de Configuración de Servidores de Correo (Zimbra, etc.)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS servicios_config (
        provider TEXT PRIMARY KEY,
        active INTEGER DEFAULT 0,
        host TEXT DEFAULT '',
        master_user TEXT DEFAULT '',
        master_pass TEXT DEFAULT ''
    )
    """)
    
    # 3. Tabla de Auditoría e Inferencia de Correos
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS analisis_correos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_uid TEXT UNIQUE NOT NULL,
        user_email TEXT NOT NULL,
        remitente TEXT,
        message_hash TEXT NOT NULL,
        phish_score REAL,
        manual_verification INTEGER DEFAULT NULL,
        inference_time REAL,
        status TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_email) REFERENCES usuarios(email)
    )
    """)
    
    # 4. Tabla de Métricas Oficiales del Modelo ML
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS modelo_metricas (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        precision REAL DEFAULT 0.0,
        exhaustividad REAL DEFAULT 0.0,
        f1_score REAL DEFAULT 0.0,
        umbral REAL DEFAULT 0.80,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 5. Tabla de Logs del Sistema (Terminal de eventos)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sistema_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        tipo TEXT NOT NULL,
        modulo TEXT NOT NULL,
        mensaje TEXT NOT NULL
    )
    """)
    
    # Sembrar configuración inicial si no existe
    cursor.execute("SELECT COUNT(*) FROM servicios_config")
    if cursor.fetchone()[0] == 0:
        zimbra_host = os.getenv("ZIMBRA_HOST", "127.0.0.1:993")
        zimbra_user = os.getenv("ZIMBRA_MASTER_USER", "admin")
        zimbra_pass = os.getenv("ZIMBRA_MASTER_PASS", "admin123")
        cursor.execute("""
        INSERT INTO servicios_config (provider, active, host, master_user, master_pass)
        VALUES ('zimbra', 1, ?, ?, ?)
        """, (zimbra_host, zimbra_user, zimbra_pass))
        
    # Sembrar métricas y umbral inicial por defecto
    cursor.execute("SELECT COUNT(*) FROM modelo_metricas")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
        INSERT INTO modelo_metricas (id, precision, exhaustividad, f1_score, umbral)
        VALUES (1, 0.95, 0.88, 0.91, 0.80)
        """)
    else:
        # Añadir columna umbral dinámicamente si no existiera de versiones viejas
        try:
            cursor.execute("ALTER TABLE modelo_metricas ADD COLUMN umbral REAL DEFAULT 0.80")
        except sqlite3.OperationalError:
            pass
        
    conn.commit()
    conn.close()
    
    registrar_log("SYSTEM", "INGESTA", "Base de datos SQLite inicializada y configurada correctamente.")

def registrar_log(tipo: str, modulo: str, mensaje: str):
    """
    Muestra un log en consola y a la vez lo persiste en la tabla sistema_logs de SQLite.
    """
    print(f"[{modulo}] [{tipo}] {mensaje}")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO sistema_logs (tipo, modulo, mensaje) VALUES (?, ?, ?)",
            (tipo, modulo, mensaje)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error persistiendo log: {e}")

def obtener_umbral() -> float:
    """
    Obtiene el umbral actual (threshold) para la clasificación de phishing.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT umbral FROM modelo_metricas WHERE id = 1")
        row = cursor.fetchone()
        conn.close()
        if row and row[0] is not None:
            return float(row[0])
    except Exception as e:
        print(f"Error obteniendo umbral: {e}")
    return 0.80

def guardar_umbral(umbral: float) -> bool:
    """
    Actualiza el umbral de phishing en la base de datos.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE modelo_metricas SET umbral = ? WHERE id = 1", (umbral,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error actualizando umbral: {e}")
        return False

def obtener_usuarios_activos() -> List[Dict[str, Any]]:
    """
    Retorna la lista de todas las cuentas registradas con estado ACTIVO.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT email, provider, auth_type, password FROM usuarios WHERE status = 'ACTIVO'")
        rows = cursor.fetchall()
        usuarios = [dict(r) for r in rows]
        conn.close()
        return usuarios
    except Exception as e:
        print(f"Error obteniendo usuarios: {e}")
        return []

def registrar_analisis(msg_uid: str, email: str, remitente: str, msg_hash: str, score: float, inference_time: float, status: str) -> bool:
    """
    Inserta un nuevo registro de auditoría de análisis de correo electrónico.
    Previene inserciones duplicadas controlando la integridad de UID.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO analisis_correos (message_uid, user_email, remitente, message_hash, phish_score, inference_time, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (msg_uid, email, remitente, msg_hash, score, inference_time, status))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False
    except Exception as e:
        print(f"Error insertando análisis: {e}")
        return False

def analisis_existe(msg_uid: str) -> bool:
    """
    Verifica si un correo electrónico (por su UID) ya fue analizado e insertado en la base de datos.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM analisis_correos WHERE message_uid = ?", (msg_uid,))
        exists = cursor.fetchone()[0] > 0
        conn.close()
        return exists
    except Exception as e:
        print(f"Error verificando UID: {e}")
        return False

def actualizar_heartbeat(email: str):
    """
    Registra la marca de tiempo actual como señal de vida del subproceso worker asociado.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE usuarios SET last_heartbeat = CURRENT_TIMESTAMP WHERE email = ?"
        , (email,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error actualizando latido: {e}")
