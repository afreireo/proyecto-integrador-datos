-- TABLA 1: Gestión de Usuarios (Multitenancy)
-- Permite que el motor de Go maneje múltiples buzones (Gmail, Outlook, Zimbra)
CREATE TABLE IF NOT EXISTS usuarios (
    email TEXT PRIMARY KEY,           -- Correo del empleado [cite: 132, 166]
    provider TEXT NOT NULL,           -- "gmail", "outlook" o "zimbra" [cite: 167, 694]
    auth_type TEXT NOT NULL,          -- "XOAUTH2" o "LOGIN" [cite: 168, 361]
    refresh_token TEXT,               -- La "llave maestra" para OAuth2 [cite: 133, 169]
    access_token TEXT,                -- Token temporal [cite: 134, 170]
    password TEXT,                    -- Contraseña para LOGIN básico (Zimbra)
    status TEXT DEFAULT 'ACTIVO',     -- 'ACTIVO' o 'ERROR' [cite: 135, 171]
    last_heartbeat DATETIME           -- Para el "pulso animado" del Dashboard [cite: 41, 362]
);

-- TABLA 2: Auditoría e Inteligencia de Correos
-- Aquí se guarda la materia prima para los velocímetros (Precision, Recall)
DROP TABLE IF EXISTS analisis_correos;

CREATE TABLE IF NOT EXISTS analisis_correos (
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- ID interno simple
    message_uid TEXT UNIQUE NOT NULL,     -- ID original
    user_email TEXT NOT NULL,
    remitente TEXT,                       -- Nuevo: Quien envía
    message_hash TEXT NOT NULL,
    phish_score REAL,
    manual_verification INTEGER DEFAULT NULL,
    inference_time REAL,
    status TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_email) REFERENCES usuarios(email)
);

    -- TABLA 3: Métricas Base del Modelo ML
    -- Almacena el desempeño inicial tras el entrenamiento manual
    CREATE TABLE IF NOT EXISTS modelo_metricas (
    id INTEGER PRIMARY KEY CHECK (id = 1), -- Solo una fila de métricas globales
    precision REAL DEFAULT 0.0,
    exhaustividad REAL DEFAULT 0.0,
    f1_score REAL DEFAULT 0.0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    -- Inicialización con datos de ejemplo (el usuario los actualizará tras entrenar)
    INSERT OR IGNORE INTO modelo_metricas (id, precision, exhaustividad, f1_score) 
    VALUES (1, 0.95, 0.88, 0.91);