# Gateway Service - cuentas y acceso autorizado

**API pública de MiGaraje** y punto de entrada del navegador a la arquitectura actual de **seis microservicios**. Centraliza autenticación, permisos y documentación Swagger, sin sustituir las API internas de Vehicles, Maintenance, Planning, Statistics y Notifications.

> **Versión Hito 3:** la instalación local recomendada se realiza desde el repositorio con `docker compose up -d --build frontend-production`. Para operaciones de usuario se utiliza `http://localhost:8090/docs`, no los Swagger internos protegidos con clave de servicio.

## Responsabilidades

- Alta de cuenta y login con correo y contraseña (`POST /api/auth/register` y `/api/auth/login`).
- Perfil (`GET/PUT /api/auth/me`) y cambio de contraseña (`POST /api/auth/change-password`).
- Sesiones JWT HS256 con caducidad de 8 horas y contraseñas derivadas con scrypt y sal aleatoria.
- Tabla `vehicle_owners`: cada cuenta solamente puede consultar y modificar sus vehículos y los recursos vinculados.
- Operaciones de vehículos, mantenimientos, reglas y tareas desde `/api/vehicles`, `/api/maintenances`, `/api/rules`, `/api/tasks`.
- Estadísticas `/api/statistics/{summary|monthly|categories|comparison}`, detalle por vehículo y notificaciones `/api/notifications`.
- **Panel de administración de solo lectura**, protegido por rol `admin`, con `GET /api/admin/overview`, `/users`, `/vehicles` y `/maintenances`.
- Endpoint interno de cuentas `/internal/users`, protegido por `X-Internal-Key`, para el escáner de recordatorios.

Los endpoints están documentados en `http://localhost:8090/docs` al ejecutar Docker Compose. Los recursos se exponen en rutas individuales (sin `/{kind}`), con esquemas de solicitud/respuesta, filtros y autenticación **HTTP Bearer** mediante el botón **Authorize**. Consulta [la guía de pruebas](../../docs/API_REST_SWAGGER.md). El navegador no debe consultar directamente los servicios de negocio.

## Configuración

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | Base PostgreSQL propia (`migaraje_gateway`) en Docker, SQLite para pruebas locales. |
| `JWT_SECRET` | Secreto aleatorio, distinto de la clave interna, es obligatorio cambiarlo antes de usar datos reales. |
| `INTERNAL_API_KEY` | Clave compartida para comunicación entre microservicios. |
| `VEHICLES_SERVICE_URL` | Dirección HTTP interna de vehículos. |
| `MAINTENANCE_SERVICE_URL` | Dirección HTTP interna de mantenimientos. |
| `PLANNING_SERVICE_URL` | Dirección HTTP interna de planificación. |
| `STATISTICS_SERVICE_URL` | Dirección HTTP interna de estadísticas. |
| `NOTIFICATIONS_SERVICE_URL` | Dirección HTTP interna de notificaciones. |

El arranque recomendado es desde la **raíz del repositorio**, tras configurar un `.env` privado a partir de `.env.example` (contraseñas PostgreSQL coherentes entre `POSTGRES_PASSWORD` y las URL de bases de datos, con `JWT_SECRET` e `INTERNAL_API_KEY` largos y distintos):

```powershell
docker compose config --quiet
docker compose up -d --build frontend-production
docker compose ps -a
```

Las migraciones se aplican en el contenedor **`gateway-migrations`** (`alembic upgrade head`) antes de iniciar el Gateway. Compose crea `migaraje_gateway` mediante `db-init`, y mapea `GATEWAY_DATABASE_URL` del `.env` raíz a `DATABASE_URL` dentro del contenedor. El Gateway se publica solo en **`127.0.0.1:8090`** para acceso local.

Accesos recomendados:

| Componente | Dirección |
|---|---|
| Interfaz web (Nginx) | `http://localhost:8081` |
| Swagger API pública | `http://localhost:8090/docs` |
| Disponibilidad del Gateway | `http://localhost:8090/health/ready` |

En producción local, Nginx reenvía `/api/` al Gateway. En el frontend de desarrollo (`8080`), las llamadas se dirigen a `http://localhost:8090/api` con CORS autorizado para ese origen.

## Datos de versiones anteriores

Los vehículos creados en una instalación **anterior al Gateway** pueden carecer de propietario en la tabla `vehicle_owners`. No se asignan automáticamente a quien inicia sesión por primera vez.

Si estás migrando una **base de datos existente** (no es necesario en una instalación nueva), realiza primero una copia de seguridad, registra una cuenta desde la web, identifica los vehículos sin propietario y ejecuta **desde la raíz del repositorio**:

```powershell
docker compose exec gateway-service python -m app.tools.claim_legacy_vehicles --email usuario@example.com --vehicle-ids 1 2
```

Sustituye correo e identificadores por los reales de tu instalación. La utilidad **no reasigna vehículos que ya pertenecen a otra cuenta** y rechaza identificadores inexistentes. No uses este comando sin verificar cuidadosamente qué datos vas a asociar.

## Pruebas

Desde `services/gateway-service`, con **Python 3.12** y las dependencias de desarrollo:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

Estas pruebas abarcan JWT, autorización, propiedad de recursos, Swagger/OpenAPI, CRUD y el panel admin. GitHub Actions también ejecuta la integración HTTP real mediante `scripts/e2e_gateway.py` y `scripts/e2e_admin.py` en **bases de datos desechables**. Estos scripts generan registros de prueba y no deben ejecutarse contra una base con datos que se desee conservar. Consulta [Pruebas](../../docs/testing.md) y [CI](../../docs/ci.md).

**Seguridad:** pensado para ejecución local. Si se publica en Internet es necesario añadir TLS/HTTPS, limitación de solicitudes, revisión de configuración de CORS, gestión robusta de secretos y pruebas adicionales de seguridad.

## Acceso administrativo de solo lectura

La migración Alembic `002_admin_role` añade el campo `users.role`, con `user` como valor inicial para todas las cuentas. Para promover una cuenta existente, ejecutar desde la raíz del proyecto:

```powershell
docker compose exec gateway-service python -m app.scripts.set_admin --email CORREO@EJEMPLO.COM
```

El nuevo rol invalida los tokens anteriores. Se debe cerrar sesión y volver a entrar. Todas las operaciones administrativas son GET: `/api/admin/overview`, `/api/admin/users`, `/api/admin/vehicles` y `/api/admin/maintenances`. Las rutas están documentadas en Swagger y comprobadas mediante el rol en el servidor. Consulta [Administración](../../docs/ADMINISTRACION.md) para el detalle de roles, listados y pruebas.

## Seguridad y alcance

- El registro público siempre crea cuentas `user`, y la promoción a `admin` se realiza desde un comando local autorizado, sin un endpoint público para cambiar roles.
- Los JWT se emiten con caducidad de **8 horas** y se invalidan cuando se cambia la contraseña o el rol de una cuenta.
- `INTERNAL_API_KEY` es una **credencial de servicio** para llamadas entre contenedores, no se introduce en el navegador ni en Swagger del Gateway.
- La configuración local de la aplicación no constituye, por sí sola, un despliegue endurecido para Internet. Antes de exponerla públicamente serían necesarios TLS/HTTPS, una gestión adecuada de secretos y una revisión adicional de controles de seguridad.

Más información: [API REST y Swagger](../../docs/API_REST_SWAGGER.md) - [Frontend](../../docs/frontend.md) - [Docker Compose](../../docs/docker.md).
