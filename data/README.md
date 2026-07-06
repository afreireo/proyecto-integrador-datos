# Capa de Persistencia (Shared Data)

ML Phishing Control utiliza una base de datos **SQLite** centralizada para facilitar la comunicación asíncrona entre los diferentes módulos. Este enfoque permite que el motor de ingesta escriba resultados rápidamente mientras el dashboard los consulta sin necesidad de una infraestructura compleja de base de datos cliente-servidor.

## Estructura de la Base de Datos (`phishing_control.db`)

### 1. Tabla `usuarios`
Gestiona el acceso multitenant a los buzones.
- `email` (PK): Identificador único del usuario.
- `provider`: "gmail", "outlook" o "zimbra".
- `auth_type`: "XOAUTH2" o "LOGIN".
- `refresh_token`: Token persistente para renovar el acceso.
- `status`: Controla si el monitoreo está activo.
- `last_heartbeat`: Timestamp de la última vez que un worker procesó este buzón.

### 2. Tabla `analisis_correos`
Auditoría de todos los correos procesados.
- `message_uid`: ID único del correo en el servidor IMAP (evita duplicados).
- `user_email`: Relación con la tabla usuarios.
- `remitente`: Dirección de correo del atacante/emisor.
- `message_hash`: Hash del cuerpo para identificar reenvíos.
- `phish_score`: Resultado de la IA (0 a 1).
- `manual_verification`: Feedback del administrador (1: Phishing real, 0: Legítimo).
- `status`: Estado del proceso (`SUCCESS`, `WARNING_INJECTED`, `FAILED`).

### 3. Tabla `modelo_metricas`
Almacena el desempeño global del modelo ML.
- `precision`, `exhaustividad`, `f1_score`: Valores calculados tras el entrenamiento.
- `updated_at`: Fecha del último entrenamiento.

## Configuración Crítica (Modo WAL)
Para permitir que múltiples procesos (Ingesta y Dashboard) accedan a la base de datos simultáneamente (lectores y escritores), la base de datos DEBE configurarse en modo **Write-Ahead Logging (WAL)**:
```sql
PRAGMA journal_mode=WAL;
```

## Pendientes
- [x] Script de inicialización `init.sql`.
- [ ] **Script de Migración**: Para añadir nuevos campos sin perder datos.
- [ ] **Backup Automático**: Tarea programada para respaldar el archivo `.db`.
- [ ] **Docker Volumes**: Asegurar que la ruta `/app/data` sea persistente en todos los contenedores.
