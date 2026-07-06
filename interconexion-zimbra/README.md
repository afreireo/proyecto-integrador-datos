# Interconexión y Consumo de Buzones (`interconexion-zimbra/`)

Este módulo se encarga del monitoreo continuo y de la mitigación activa sobre los buzones de correo configurados en el sistema.

---

## ⚙️ Componentes Principales

1. **Workers IMAP Dinámicos (`imap_worker.py`)**:
   * Implementa el orquestador principal que monitorea en tiempo real la tabla de usuarios en la base de datos sqlite.
   * Levanta un hilo en segundo plano (`iniciar_worker_email`) para cada buzón activo.
   * Se conecta vía **IMAP SSL** al servidor de Zimbra / Docker-Mailserver de forma concurrente, autenticándose con el mecanismo de **Master User** (`usuario*master_user`).
   * Escanea periódicamente la bandeja de entrada, procesa los mensajes con el motor de Machine Learning y, si el score supera el umbral de detección, clona la conversación inyectando una advertencia de seguridad HTML (`IMAP APPEND`) con el header original.

2. **Simulador de Tráfico (`simulator.py`)**:
   * Genera flujos de correo electrónico ficticios de manera periódica (seguros y phishing) e interactúa con el motor de inferencia y la base de datos.
   * Sirve para testear y validar la funcionalidad del panel de control de forma local sin requerir un servidor IMAP real en línea.

---

## 📂 Archivos del Componente

* [`imap_worker.py`](file:///home/user/Workspace/proyecto-integrador-datos/interconexion-zimbra/imap_worker.py): Orquestador y trabajadores de lectura IMAP y mitigación por banner.
* [`simulator.py`](file:///home/user/Workspace/proyecto-integrador-datos/interconexion-zimbra/simulator.py): Simulador de flujos de correo.
