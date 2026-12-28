# Notifications Service - avisos y recordatorios

Microservicio FastAPI independiente con tablas `notification_preferences` y `notifications` y su propia base de datos lógica `migaraje_notifications` en PostgreSQL 17. Forma parte de la arquitectura de seis microservicios de MiGaraje.

El navegador no lo consulta directamente: utiliza el **Gateway** (`/api/notifications...`), que exige JWT y comprueba la identidad de la cuenta. Las rutas internas de Notifications están protegidas por `INTERNAL_API_KEY` (`X-Internal-Key`) en Docker Compose y el puerto **8004 no se publica al anfitrión**.

## Funcionalidades

- Genera avisos basados en fechas próximas/vencidas y kilometraje registrado, con hitos de **90, 30, 7 y 1 día** configurables y avisos por proximidad a un umbral de km.
- Evita duplicados para un mismo usuario, tarea, vencimiento y plazo.
- Conserva el estado leído/no leído, la configuración del usuario y el resultado del envío de correo opcional.
- Ejecuta un escaneo periódico (por defecto cada 3600 segundos) mientras el servicio esté activo, permite invocar escaneos manuales desde el Gateway.
- Soporta servidor SMTP con STARTTLS si se configura y el usuario activa el envío.

## Endpoints internos

| Método | Ruta | Función |
|---|---|---|
| GET | `/notifications/{user_id}` | Listar los últimos avisos. |
| GET/PUT | `/notifications/{user_id}/preferences` | Consultar y actualizar configuración. |
| POST | `/notifications/{user_id}/scan` | Solicitar comprobación de vencimientos. |
| PATCH | `/notifications/{user_id}/{notification_id}/read` | Marcar aviso como leído. |
| POST | `/notifications/{user_id}/test` | Enviar correo de prueba, máximo uno cada 10 minutos para esa preferencia de usuario. |
| DELETE | `/notifications/{user_id}/vehicle/{vehicle_id}` | Limpieza interna de los avisos asociados a un vehículo eliminado. |
| DELETE | `/notifications/{user_id}/task/{task_id}` | Limpieza interna de avisos al eliminar una tarea. |
| GET | `/health`, `/health/live`, `/health/ready` | Comprobar la salud del servicio. |

`INTERNAL_API_KEY` protege todas las rutas internas que no sean de salud. El **Gateway** es el responsable de la identidad, los permisos y la propiedad de los vehículos del usuario. Los dos endpoints `DELETE` son **operaciones internas de limpieza**, no rutas públicas para gestionar arbitrariamente avisos de otras cuentas. Las operaciones que sí usa la interfaz se documentan en [API REST y Swagger](../../docs/API_REST_SWAGGER.md).

## Variables de entorno

`DATABASE_URL`, `INTERNAL_API_KEY`, `PLANNING_SERVICE_URL`, `VEHICLES_SERVICE_URL`, `GATEWAY_SERVICE_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `NOTIFICATION_INTERVAL_SECONDS`.

En Docker Compose, el `.env` raíz contiene `NOTIFICATIONS_DATABASE_URL` y `compose.yaml` lo transmite al contenedor bajo el nombre **`DATABASE_URL`**. `notifications-migrations` aplica Alembic antes del inicio. Si no se configura SMTP, los **avisos internos de la aplicación siguen funcionando**, pero el servicio no enviará mensajes de correo. El escáner periódico se inicia con el microservicio, y el valor predeterminado es 3600 segundos.

Desde la raíz del repositorio, para arrancar MiGaraje con PostgreSQL, las migraciones y los servicios dependientes:

```powershell
docker compose up -d --build frontend-production
docker compose ps -a
docker compose logs --tail 80 notifications-service
```

Para ejecutar los tests **desde el directorio `services/notifications-service`**, con Python 3.12 y dependencias de desarrollo instaladas:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

La ejecución completa de integración y las validaciones se automatizan con [GitHub Actions](../../.github/workflows/ci.yml).

**Límites:** no hay predicción automática de kilómetros, notificaciones push ni envío de correos cuando no se configura SMTP. Para alojarlo en Internet hacen falta controles de seguridad y monitorización adicionales.

## Comprobaciones de salud y documentación

- `GET /health` ejecuta `SELECT 1` en la base de Notificaciones con un máximo de 1,5 s. Devuelve 503 si falla. Consulta las [sondas de salud](../../docs/health-checks.md) y los [logs JSON](../../docs/logs-json.md).
- `GET /health/live`: confirma que el proceso responde.
- `GET /health/ready`: verifica conexión con `migaraje_notifications`.
- **La aplicación web y Swagger para usuarios** están disponibles en `http://localhost:8081` y `http://localhost:8090/docs`, respectivamente.
- [Notificaciones en la API pública](../../docs/API_REST_SWAGGER.md) y [Pruebas](../../docs/testing.md).
