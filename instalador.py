import os
import sys
import platform
import subprocess

def main():
    print("="*60)
    # Tono formal e impersonal
    print(" SISTEMA ML PHISHING CONTROL - PROGRAMA DE INSTALACION ")
    print("="*60)

    # 1. Identificar el sistema operativo
    sistema = platform.system()
    print(f"[*] Sistema operativo detectado: {sistema}")
    
    # 2. Definir la ruta del entorno virtual (.venv) en la raiz
    base_dir = os.path.dirname(os.path.abspath(__file__))
    venv_dir = os.path.join(base_dir, ".venv")
    
    # 3. Crear el entorno virtual si no existe
    if not os.path.exists(venv_dir):
        print("[*] No se detecto un entorno virtual. Creando entorno (.venv)...")
        try:
            # Crea el entorno utilizando el interprete actual de Python
            subprocess.run([sys.executable, "-m", "venv", venv_dir], check=True)
            print("[+] Entorno virtual creado exitosamente.")
        except Exception as e:
            print(f"[!] Error al crear el entorno virtual: {e}")
            sys.exit(1)
    else:
        print("[*] Entorno virtual (.venv) ya existente.")

    # 4. Determinar las rutas de los ejecutables dentro del venv segun el sistema operativo
    if sistema == "Windows":
        python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
        pip_exe = os.path.join(venv_dir, "Scripts", "pip.exe")
    else:
        python_exe = os.path.join(venv_dir, "bin", "python")
        pip_exe = os.path.join(venv_dir, "bin", "pip")

    # 5. Instalar o actualizar dependencias desde requirements.txt
    req_path = os.path.join(base_dir, "requirements.txt")
    if os.path.exists(req_path):
        print("[*] Instalando dependencias utilizando pip del entorno virtual...")
        try:
            # Asegurar pip actualizado
            subprocess.run([python_exe, "-m", "pip", "install", "--upgrade", "pip"], check=True)
            # Instalar requerimientos
            subprocess.run([pip_exe, "install", "-r", req_path], check=True)
            print("[+] Dependencias instaladas con exito.")
        except Exception as e:
            print(f"[!] Error al instalar dependencias: {e}")
            sys.exit(1)
    else:
        print("[!] Advertencia: No se encontro el archivo requirements.txt.")

    # 6. Obtener el puerto de conexion configurado en el archivo .env
    port = "8182"  # Puerto por defecto
    env_path = os.path.join(base_dir, ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip().startswith("DASHBOARD_PORT"):
                        parts = line.split("=")
                        if len(parts) > 1:
                            port = parts[1].strip().strip('"').strip("'")
                            break
        except Exception:
            pass

    # 7. Retroalimentacion de exito con enlaces de acceso
    print("\n" + "="*60)
    print(" INSTALACION COMPLETADA SATISFACTORIAMENTE ")
    print("="*60)
    print("El entorno virtual ha sido configurado y las dependencias estan listas.")
    print("\nEnlaces de acceso del servidor local:")
    print(f"- Panel de control (Dashboard): http://localhost:{port}")
    print(f"- Documentacion interactiva de la API: http://localhost:{port}/docs")
    print("="*60 + "\n")
    
    # 8. Arrancar la aplicacion iniciando iniciar.py con el python del venv
    iniciar_script = os.path.join(base_dir, "iniciar.py")
    print("[*] Arrancando aplicacion en segundo plano...")
    try:
        subprocess.run([python_exe, iniciar_script])
    except KeyboardInterrupt:
        print("\n[+] Servidor detenido por el usuario.")
    except Exception as e:
        print(f"[!] Error al iniciar la aplicacion: {e}")

if __name__ == "__main__":
    main()
