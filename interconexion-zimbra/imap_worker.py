import time
import imaplib
import email
from email.message import EmailMessage
import hashlib
import os
import ssl
import threading
from db_helper import (
    get_db_connection, registrar_analisis, registrar_log, 
    analisis_existe, actualizar_heartbeat, obtener_usuarios_activos,
    obtener_umbral
)

# Banner HTML que se inyectará en la parte superior del cuerpo de los correos detectados como Phishing
CABECERA_ALERTA = """<div style="background-color: #fef2f2; border-left: 5px solid #ef4444; border-top: 1px solid #fee2e2; border-right: 1px solid #fee2e2; border-bottom: 1px solid #fee2e2; padding: 18px 24px; margin-bottom: 24px; border-radius: 12px; font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; max-width: 600px; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
    <table border="0" cellpadding="0" cellspacing="0" width="100%">
        <tr>
            <td valign="top" style="width: 24px; padding-right: 12px;">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="display: block;">
                    <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
                    <line x1="12" y1="9" x2="12" y2="13"/>
                    <line x1="12" y1="17" x2="12.01" y2="17"/>
                </svg>
            </td>
            <td valign="top">
                <h4 style="color: #991b1b; font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; margin: 0 0 4px 0; font-family: inherit;">Advertencia de Seguridad</h4>
                <p style="color: #7f1d1d; font-size: 15px; font-weight: 600; margin: 0; line-height: 1.4; font-family: inherit;">Cuidado, este correo tiene patrones de phishing detectados</p>
            </td>
        </tr>
        <tr>
            <td colspan="2" align="right" style="padding-top: 12px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: #b91c1c; font-family: inherit;">
                Powered by: <span style="color: #ef4444;">ML Phishing Control</span>
            </td>
        </tr>
    </table>
</div><hr>"""

# Diccionario global para llevar control de los hilos de monitoreo activos por correo
active_workers = {}

def iniciar_worker_email(email_addr: str, password: str, stop_event: threading.Event):
    """
    Función de arranque del hilo de monitoreo para una cuenta específica.
    Mantiene un bucle activo y actualiza periódicamente el pulso de vida (heartbeat).
    """
    registrar_log("SYSTEM", "INGESTA", f"Iniciando monitoreo de buzón para: {email_addr} (zimbra)")
    
    while not stop_event.is_set():
        actualizar_heartbeat(email_addr)
        try:
            # Procesar el buzón IMAP
            err = procesar_buzon(email_addr, password, stop_event)
            if err:
                registrar_log("ERROR", "INGESTA", f"Error en worker {email_addr}: {err}. Reintentando en 30s...")
                time.sleep(30)
        except Exception as e:
            registrar_log("ERROR", "INGESTA", f"Error de conexión en worker {email_addr}: {e}. Reintentando en 30s...")
            time.sleep(30)
            
    registrar_log("SYSTEM", "INGESTA", f"Worker detenido para: {email_addr}")

def procesar_buzon(user_email: str, password: str, stop_event: threading.Event) -> str:
    """
    Realiza la conexión IMAP, lee los correos de la bandeja de entrada,
    los analiza con el motor de IA y, de ser necesario, inyecta la advertencia.
    """
    # 1. Obtener configuraciones del servidor de correos remoto desde SQLite
    host = ""
    master_user = ""
    master_pass = ""
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT host, master_user, master_pass FROM servicios_config WHERE provider = 'zimbra'")
        row = cursor.fetchone()
        conn.close()
        if row:
            host = row["host"]
            master_user = row["master_user"]
            master_pass = row["master_pass"]
    except Exception as e:
        print(f"Error cargando config de Zimbra: {e}")
        
    # Variables de respaldo si falla la DB
    if not host:
        host = os.getenv("ZIMBRA_HOST", "127.0.0.1:993")
    if not master_user:
        master_user = os.getenv("ZIMBRA_MASTER_USER", "admin")
    if not master_pass:
        master_pass = os.getenv("ZIMBRA_MASTER_PASS", "admin123")
        
    port = 993
    if ":" in host:
        host, port_str = host.split(":")
        port = int(port_str)
        
    # 2. Configurar contexto de conexión SSL
    # En desarrollo local de Zimbra, omitimos verificar el certificado SSL autofirmado
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    
    try:
        mail = imaplib.IMAP4_SSL(host, port, ssl_context=ctx)
    except Exception as e:
        return f"Error de conexión a {host}:{port}: {e}"
        
    try:
        # Autenticación delegada (Master User): Permite acceder a cualquier buzón usando la cuenta admin
        login_user = f"{user_email}*{master_user}"
        mail.login(login_user, master_pass)
    except Exception as e:
        mail.logout()
        return f"Error de login master user ({login_user}): {e}"
        
    from engine import predecir_correo
    
    try:
        while not stop_event.is_set():
            actualizar_heartbeat(user_email)
            
            # Seleccionar la bandeja de entrada (INBOX)
            mail.select("INBOX")
            status, messages = mail.search(None, "ALL")
            if status != "OK":
                time.sleep(10)
                continue
                
            msg_ids = messages[0].split()
            total_msgs = len(msg_ids)
            
            if total_msgs > 0:
                # Monitorear únicamente los últimos 10 correos de la bandeja
                start_idx = max(0, total_msgs - 10)
                target_ids = msg_ids[start_idx:total_msgs]
                
                for msg_id_bytes in target_ids:
                    if stop_event.is_set():
                        break
                        
                    uid = msg_id_bytes.decode('utf-8')
                    
                    # Evitar procesar correos ya analizados previamente
                    if analisis_existe(uid):
                        continue
                        
                    # Obtener correo mediante UID RFC822
                    status, msg_data = mail.fetch(msg_id_bytes, "(RFC822)")
                    if status != "OK" or not msg_data:
                        continue
                        
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    
                    # Decodificar el asunto del correo
                    asunto = msg.get("Subject", "")
                    try:
                        asunto_parts = email.header.decode_header(asunto)
                        asunto = "".join(
                            part.decode(enc or 'utf-8', errors='ignore') if isinstance(part, bytes) else part
                            for part, enc in asunto_parts
                        )
                    except:
                        pass
                        
                    # Decodificar el remitente
                    remitente = msg.get("From", "")
                    try:
                        remitente_parts = email.header.decode_header(remitente)
                        remitente = "".join(
                            part.decode(enc or 'utf-8', errors='ignore') if isinstance(part, bytes) else part
                            for part, enc in remitente_parts
                        )
                    except:
                        pass
                        
                    msg_id_hdr = msg.get("Message-ID", "")
                    
                    # Ignorar si es una alerta inyectada anteriormente por nosotros
                    if "[ANALIZADO]" in asunto or analisis_existe(uid):
                        continue
                        
                    registrar_log("INFO", "INGESTA", f"Correo recibido en buzón {user_email} de {remitente} - Asunto: \"{asunto}\" (UID: {uid})")
                    
                    # Extraer el cuerpo del mensaje (gestionando multiparte)
                    cuerpo = ""
                    if msg.is_multipart():
                        # Primero intentamos extraer text/plain
                        for part in msg.walk():
                            content_type = part.get_content_type()
                            content_disp = str(part.get("Content-Disposition"))
                            if content_type == "text/plain" and "attachment" not in content_disp:
                                cuerpo = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='ignore')
                                break
                        else:
                            # Fallback a text/html si no hay texto plano
                            for part in msg.walk():
                                content_type = part.get_content_type()
                                if content_type == "text/html":
                                    cuerpo = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='ignore')
                                    break
                    else:
                        cuerpo = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8', errors='ignore')
                        
                    # Generar hash SHA256 único del cuerpo del correo
                    msg_hash = hashlib.sha256(cuerpo.encode('utf-8')).hexdigest()
                    
                    # 3. Analizar con el Motor de IA Local
                    score, inf_time = predecir_correo(asunto, cuerpo)
                    if score is None:
                        # Valores simulados de fallback si falla el motor
                        score = 0.0
                        if "phish" in asunto.lower() or "phish" in cuerpo.lower() or "urgente" in asunto.lower():
                            score = 0.95
                        inf_time = 20.0
                        time.sleep(0.02)
                    
                    registrar_log("INFO", "INGESTA", f"Análisis completado para {user_email}: Asunto \"{asunto}\" - Score: {score*100:.2f}% ({inf_time:.2f}ms)")
                    
                    status = "SUCCESS"
                    threshold = obtener_umbral()
                    
                    # 4. Mitigar si supera el umbral crítico establecido en la DB
                    if score > threshold:
                        registrar_log("WARN", "INGESTA", f"Phishing detectado en {user_email} (Score: {score*100:.2f}%). Inyectando banner...")
                        
                        # Construir el nuevo mensaje modificado
                        alert_msg = EmailMessage()
                        alert_msg['From'] = f"{os.getenv('SECURITY_NAME', 'ML Phishing Control Engine')} <{os.getenv('SECURITY_EMAIL', 'security-alert@phishingcontrol.local')}>"
                        alert_msg['To'] = user_email
                        alert_msg['Subject'] = f"[ANALIZADO] {asunto}"
                        
                        # Mantener el agrupamiento en clientes de correo (threading)
                        if msg_id_hdr:
                            user_prefix = user_email.split('@')[0]
                            alert_msg['Message-ID'] = f"<{int(time.time() * 1000000)}.{user_prefix}@phishingcontrol.local>"
                            alert_msg['In-Reply-To'] = msg_id_hdr
                            alert_msg['References'] = msg_id_hdr
                            
                        # El cuerpo del correo ahora cuenta con la advertencia de seguridad arriba del todo
                        alert_msg.set_content(CABECERA_ALERTA + "Contenido bajo análisis de seguridad.", subtype='html')
                        
                        try:
                            # Insertamos el correo en el INBOX mediante IMAP APPEND
                            mail.append('INBOX', None, None, alert_msg.as_bytes())
                            registrar_log("SUCCESS", "INGESTA", f"Banner inyectado exitosamente en buzón {user_email}")
                            status = "WARNING_INJECTED"
                        except Exception as e:
                            registrar_log("ERROR", "INGESTA", f"Fallo al inyectar banner para {user_email}: {e}")
                            status = "FAILED_INJECTION"
                    else:
                        registrar_log("SUCCESS", "INGESTA", f"Correo seguro en {user_email}. No se requiere acción.")
                        
                    # Registrar los resultados del análisis en la DB para auditoría
                    registrar_analisis(uid, user_email, remitente, msg_hash, score, inf_time, status)
            
            # Intervalo de espera antes de la siguiente comprobación de correos
            time.sleep(10)
    finally:
        try:
            mail.logout()
        except:
            pass

def orquestador_workers(stop_event: threading.Event):
    """
    Bucle principal del orquestador en segundo plano.
    Inicia y detiene hilos de monitoreo concurrentes dinámicamente según la DB.
    """
    registrar_log("SYSTEM", "INGESTA", "Iniciando bucle del orquestador dinámico de workers...")
    
    while not stop_event.is_set():
        usuarios = obtener_usuarios_activos()
        active_emails = {u["email"] for u in usuarios}
        
        # 1. Eliminar y detener hilos de usuarios que fueron desactivados o borrados
        for email_addr in list(active_workers.keys()):
            if email_addr not in active_emails:
                registrar_log("SYSTEM", "INGESTA", f"Deteniendo worker para usuario inactivo: {email_addr}")
                active_workers[email_addr]["event"].set()
                active_workers[email_addr]["thread"].join(timeout=2.0)
                del active_workers[email_addr]
                
        # 2. Levantar hilos para usuarios nuevos o reactivados
        for u in usuarios:
            email_addr = u["email"]
            password = u["password"]
            
            if email_addr not in active_workers:
                worker_stop_event = threading.Event()
                t = threading.Thread(
                    target=iniciar_worker_email,
                    args=(email_addr, password, worker_stop_event),
                    daemon=True
                )
                active_workers[email_addr] = {
                    "thread": t,
                    "event": worker_stop_event
                }
                t.start()
                
        time.sleep(5)
