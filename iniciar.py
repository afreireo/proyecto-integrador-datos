import os
import sys
import threading
import uvicorn
from dotenv import load_dotenv

# 1. Configurar rutas y agregar módulos al path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE_DIR, "dashboard"))
sys.path.insert(0, os.path.join(BASE_DIR, "motor-ml"))
sys.path.insert(0, os.path.join(BASE_DIR, "interconexion-zimbra"))

# 2. Cargar variables de entorno
load_dotenv(os.path.join(BASE_DIR, ".env"))

# 3. Importar módulos de sus respectivas carpetas reorganizadas
from db_helper import inicializar_db, registrar_log
from simulator import ejecutar_simulacion
from imap_worker import orquestador_workers
from app import app

if __name__ == "__main__":
    # Asegurar base de datos inicializada
    inicializar_db()
    
    # Determinar modo simulación
    simulate_mode = "--simulate" in sys.argv or os.getenv("SIMULATE", "false").lower() in ("true", "1", "yes")
    
    stop_event = threading.Event()
    background_thread = None
    
    if simulate_mode:
        registrar_log("SYSTEM", "INGESTA", "Arrancando worker de simulación en segundo plano...")
        background_thread = threading.Thread(target=ejecutar_simulacion, daemon=True)
    else:
        registrar_log("SYSTEM", "INGESTA", "Arrancando orquestador de IMAP local (Zimbra) en segundo plano...")
        background_thread = threading.Thread(target=orquestador_workers, args=(stop_event,), daemon=True)
        
    background_thread.start()
    
    # Arrancar servidor web FastAPI
    port = int(os.getenv("DASHBOARD_PORT", "8182"))
    registrar_log("SYSTEM", "WEB", f"Iniciando servidor FastAPI en puerto {port}")
    
    try:
        # El reload=False es necesario para evitar doble ejecución de hilos daemon al recargar
        uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
    finally:
        # Detener workers ordenadamente si es necesario
        stop_event.set()
        registrar_log("SYSTEM", "WEB", "Apagando servicios...")
