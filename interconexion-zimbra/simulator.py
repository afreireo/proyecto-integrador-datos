import time
import random
import hashlib
import os
from datetime import datetime
from db_helper import get_db_connection, registrar_analisis, registrar_log, actualizar_heartbeat, obtener_umbral

# Lista de correos de prueba de ejemplo (Phishing y Legítimos) en español
CORREOS_EJEMPLO = [
    # Ejemplos de Phishing
    {
        "remitente": "seguridad@banco-verificacion.com",
        "asunto": "Urgente: Confirmación de identidad requerida",
        "cuerpo": "Estimado cliente, detectamos actividad sospechosa en su cuenta. Por favor ingrese a http://bancoclon.com/seguridad para verificar sus datos inmediatamente.",
    },
    {
        "remitente": "soporte@microsoft-seguro.com",
        "asunto": "Acceso bloqueado en su cuenta de Outlook",
        "cuerpo": "Alguien intentó iniciar sesión desde un dispositivo desconocido. Confirme su identidad ingresando a http://microsoft-seguro.com para evitar la suspensión.",
    },
    {
        "remitente": "aduanas@correos-tasas.com",
        "asunto": "Su paquete tiene un pago de aduana pendiente",
        "cuerpo": "Estimado destinatario, su envío está retenido en la aduana de Madrid. Para liberarlo, realice el pago de 1.99€ en http://correos-tasas.com.",
    },
    {
        "remitente": "premios@amazon-gratificaciones.com",
        "asunto": "¡Felicidades! Has sido seleccionado para ganar un iPhone 15",
        "cuerpo": "Amazon está premiando a sus clientes leales. Responda esta encuesta de 2 minutos en http://amazon-gratificaciones.com/premio para reclamar su recompensa.",
    },
    # Ejemplos de Correos Legítimos
    {
        "remitente": "jefe@empresa.com",
        "asunto": "Reunión de planificación de sprint el lunes",
        "cuerpo": "Hola equipo, recuerden que el lunes a las 9:00 AM tendremos la sesión de planificación semanal en la sala habitual.",
    },
    {
        "remitente": "recursos-humanos@empresa.com",
        "asunto": "Novedades y cumpleaños del mes de Junio",
        "cuerpo": "Felicitamos a todos nuestros compañeros que cumplen años esta semana. Les deseamos lo mejor en su día.",
    },
    {
        "remitente": "analista@empresa.com",
        "asunto": "Reporte mensual de ventas de mayo",
        "cuerpo": "Adjunto el reporte en Excel con las ventas cerradas al 31 de mayo. Tuvimos un crecimiento sostenido del 8%.",
    },
    {
        "remitente": "notificaciones@github.com",
        "asunto": "[GitHub] Pull request merged: feat/integration",
        "cuerpo": "El pull request para integrar el motor ML fue aprobado y fusionado satisfactoriamente por el equipo de QA.",
    },
]

def ejecutar_simulacion():
    """
    Simula de forma continua la llegada de correos a cuentas simuladas en SQLite.
    Permite probar el dashboard en tiempo real sin una infraestructura real de correo Zimbra.
    """
    registrar_log("SYSTEM", "INGESTA", "INICIANDO MODO SIMULACIÓN MULTI-BUZÓN (Zimbra)")
    
    # 1. Registrar usuarios de prueba en la base de datos si no existen
    simulados = [
        {"email": "empleado.zimbra1@phishingcontrol.local", "provider": "zimbra", "auth": "LOGIN", "pass": "test123"},
        {"email": "empleado.zimbra2@phishingcontrol.local", "provider": "zimbra", "auth": "LOGIN", "pass": "test123"},
    ]
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        for s in simulados:
            cursor.execute(
                "INSERT OR IGNORE INTO usuarios (email, provider, auth_type, password, status) VALUES (?, ?, ?, ?, 'ACTIVO')",
                (s["email"], s["provider"], s["auth"], s["pass"])
            )
        conn.commit()
        conn.close()
        for s in simulados:
            registrar_log("SYSTEM", "INGESTA", f"Usuario simulado registrado/activo: {s['email']}")
    except Exception as e:
        registrar_log("ERROR", "INGESTA", f"Error creando usuarios simulados: {e}")
        
    from engine import predecir_correo
    
    # 2. Bucle infinito de tráfico simulado
    while True:
        # Esperar un tiempo aleatorio entre 10 y 15 segundos entre cada correo recibido
        intervalo = random.randint(10, 15)
        time.sleep(intervalo)
        
        # Elegir usuario destino y correo muestra de forma aleatoria
        user = random.choice(simulados)
        correo = random.choice(CORREOS_EJEMPLO)
        
        actualizar_heartbeat(user["email"])
        
        uid = f"SIM-{int(time.time() * 1000)}"
        registrar_log("INFO", "INGESTA", f"[SIMULACIÓN] Correo recibido en buzón de {user['email']} - De: {correo['remitente']} - Asunto: \"{correo['asunto']}\" (UID: {uid})")
        
        # Generar un hash único
        msg_hash = hashlib.sha256(correo["cuerpo"].encode('utf-8')).hexdigest()
        
        # 3. Clasificación usando el motor ML local
        score, inf_time = predecir_correo(correo["asunto"], correo["cuerpo"])
        if score is None:
            # Fallback simple si el clasificador no está entrenado o cargado
            es_sospechoso = any(x in (correo["asunto"] + " " + correo["cuerpo"]).lower() for x in ["urgente", "verificar", "bancoclon", "tasas", "premio", "suspensión"])
            score = 0.95 if es_sospechoso else 0.05
            inf_time = 20.0
            time.sleep(0.02)
        
        registrar_log("INFO", "INGESTA", f"Análisis completado para {user['email']}: Asunto \"{correo['asunto']}\" - Score: {score*100:.2f}% ({inf_time:.2f}ms)")
        
        status = "SUCCESS"
        threshold = obtener_umbral()
            
        # 4. Decisión de inyección simulada
        if score > threshold:
            registrar_log("WARN", "INGESTA", f"Phishing detectado en {user['email']} (Score: {score*100:.2f}%). [Simulando inyección de banner en buzón]")
            status = "WARNING_INJECTED"
        else:
            registrar_log("SUCCESS", "INGESTA", f"Correo seguro en {user['email']}. No se requiere acción.")
            
        # Registrar en la base de datos
        registrar_analisis(uid, user["email"], correo["remitente"], msg_hash, score, inf_time, status)
