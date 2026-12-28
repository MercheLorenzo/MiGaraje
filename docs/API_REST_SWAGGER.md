# MiGaraje - Guía de la API REST y Swagger

> El Gateway expone la API de usuario de MiGaraje. La versión OpenAPI describe el contrato de esta API. La [versión del proyecto](../README.md#versión-y-acceso) corresponde al conjunto de servicios, frontend y despliegue.

## 1. Objetivo y accesos

El **Gateway** centraliza los endpoints públicos de MiGaraje, valida los tokens JWT y limita el acceso a los recursos de cada cuenta. El navegador no se comunica directamente con las bases de datos ni necesita las credenciales de los microservicios internos.

| Componente | Dirección local | Uso |
|---|---|---|
| Frontend de producción | `http://localhost:8081` | Aplicación web funcional |
| Frontend de desarrollo | `http://localhost:8080` | Edición y recarga de la interfaz |
| Swagger UI del Gateway | `http://localhost:8090/docs` | Probar operaciones públicas |
| ReDoc | `http://localhost:8090/redoc` | Consultar la documentación del contrato |
| OpenAPI JSON | `http://localhost:8090/openapi.json` | Especificación de la API |
| Estado del Gateway | `http://localhost:8090/health/ready` | Comprobar disponibilidad y base de datos |

Los puertos `8000`, `8001` y `8002` corresponden a los microservicios originales y están publicados solo en `127.0.0.1` como acceso de diagnóstico. **Statistics (`8003`) y Notifications (`8004`) no están publicados al anfitrión**. Sus funciones públicas se consultan mediante el Gateway (`8090`). El endpoint `/internal/users` es exclusivamente interno y no aparece en OpenAPI.

## 2. Preparar una instalación para probar la API

Desde la carpeta raíz del repositorio, en PowerShell:

```powershell
# Solo en una instalación nueva, no sobrescribas un .env existente.
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Usa la misma contraseña en `POSTGRES_PASSWORD`, las cinco URL `*_DATABASE_URL` y la heredada `DATABASE_URL`. Genera dos valores distintos y aleatorios para `JWT_SECRET` e `INTERNAL_API_KEY`. El [arranque local](../README.md#ejecución-local) automatiza este paso. Mantén `.env` fuera de Git.

Inicia el frontend de producción y los servicios dependientes:

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

Docker Compose prepara PostgreSQL 17, crea las bases de datos que falten y ejecuta las migraciones Alembic antes de arrancar los servicios. Abre luego `http://localhost:8090/docs`.

**Advertencia:** Swagger ejecuta operaciones reales. Para practicar altas y borrados, usa una cuenta y registros ficticios, no ejecutes las acciones de esta guía sobre datos que quieras conservar.

## 3. Autenticarse en Swagger

1. Abre `http://localhost:8090/docs`.
2. Ejecuta `POST /api/auth/register` para crear una cuenta o `POST /api/auth/login` si ya existe.
3. Pulsa **Try it out**, introduce los campos requeridos y elige **Execute**.
4. Copia el campo `token` de la respuesta, sin las comillas.
5. Pulsa **Authorize** y pega el token en el esquema **HTTPBearer**, sin escribir de nuevo la palabra `Bearer`.
6. Ya puedes probar las rutas protegidas. Si recibes **401**, vuelve a autenticarte y actualiza la autorización.

El frontend también utiliza JWT, pero su sesión y la autorización de Swagger se gestionan por separado. No debes pegar `INTERNAL_API_KEY` en Swagger, en el navegador o en el repositorio.

## 4. Catálogo de endpoints públicos

Los métodos y rutas siguientes corresponden al Gateway. Salvo registro, login y salud, requieren autenticación.

### 4.1. Cuenta y autenticación

| Método | Ruta | Acción |
|---|---|---|
| `POST` | `/api/auth/register` | Crear cuenta normal (rol `user`) |
| `POST` | `/api/auth/login` | Iniciar sesión y obtener JWT |
| `GET` | `/api/auth/me` | Consultar perfil |
| `PUT` | `/api/auth/me` | Cambiar nombre completo |
| `POST` | `/api/auth/change-password` | Cambiar contraseña e invalidar tokens anteriores |

La contraseña debe tener entre **10 y 128 caracteres**. El registro no permite obtener el rol administrador enviando un campo adicional.

### 4.2. Vehículos

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/vehicles` | Listar vehículos propios |
| `POST` | `/api/vehicles` | Crear vehículo |
| `GET` | `/api/vehicles/{vehicle_id}` | Consultar un vehículo propio |
| `PUT` | `/api/vehicles/{vehicle_id}` | Actualizarlo, incluido kilometraje |
| `DELETE` | `/api/vehicles/{vehicle_id}` | Eliminarlo y limpiar registros relacionados mediante otros servicios |

### 4.3. Historial de mantenimientos

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/maintenances` | Listar intervenciones propias, filtro opcional `vehicle_id` |
| `POST` | `/api/maintenances` | Crear una intervención |
| `GET` | `/api/maintenances/{record_id}` | Consultarla |
| `PUT` | `/api/maintenances/{record_id}` | Actualizarla |
| `DELETE` | `/api/maintenances/{record_id}` | Eliminarla |

### 4.4. Reglas periódicas

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/rules` | Listar reglas propias, filtro opcional `vehicle_id` |
| `POST` | `/api/rules` | Crear regla |
| `GET` | `/api/rules/{record_id}` | Consultarla |
| `PUT` | `/api/rules/{record_id}` | Actualizarla |
| `DELETE` | `/api/rules/{record_id}` | Borrar regla y tareas vinculadas |
| `POST` | `/api/rules/{rule_id}/generate` | Generar tarea del siguiente vencimiento |

Una regla debe incluir al menos un intervalo positivo: `interval_days`, `interval_months` o `interval_kilometers`.

### 4.5. Tareas

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/tasks` | Listar tareas, filtros opcionales `vehicle_id` y `status` |
| `POST` | `/api/tasks` | Crear tarea |
| `GET` | `/api/tasks/{record_id}` | Consultarla |
| `PUT` | `/api/tasks/{record_id}` | Actualizarla |
| `DELETE` | `/api/tasks/{record_id}` | Eliminarla |
| `PATCH` | `/api/tasks/{task_id}/complete` | Marcar como completada |

El filtro `status` admite **`pending`**, **`upcoming`**, **`overdue`** y **`completed`**. Para crear una tarea debe indicarse `due_date`, `due_mileage` o ambos, su clasificación puede depender de la fecha y del kilometraje actual del vehículo.

### 4.6. Estadísticas

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/statistics/summary` | Totales y coste medio |
| `GET` | `/api/statistics/monthly` | Gastos y operaciones por mes |
| `GET` | `/api/statistics/categories` | Distribución por categorías |
| `GET` | `/api/statistics/comparison` | Comparación de vehículos |
| `GET` | `/api/statistics/vehicles/{vehicle_id}` | Informe de un vehículo propio |

Todas estas rutas admiten el parámetro opcional `year`. Las cuatro primeras también admiten `vehicle_id`. El Gateway limita las consultas a los vehículos asociados a la sesión.

### 4.7. Notificaciones

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/notifications` | Listar avisos del usuario |
| `POST` | `/api/notifications/scan` | Analizar vencimientos y generar avisos |
| `GET` | `/api/notifications/preferences` | Consultar preferencias |
| `PUT` | `/api/notifications/preferences` | Modificarlas |
| `PATCH` | `/api/notifications/{notification_id}/read` | Marcar un aviso como leído |
| `POST` | `/api/notifications/test` | Probar correo de notificación, si SMTP está configurado |

`reminder_offsets_days` admite entre uno y cuatro valores sin repetir, elegidos únicamente entre **1, 7, 30 y 90 días**. Las notificaciones internas funcionan sin configurar SMTP. La prueba de envío de correo puede responder **503** si SMTP no está disponible o **429** si se repite antes de diez minutos.

### 4.8. Administración: solo lectura

Estas rutas están reservadas a cuentas con rol `admin`:

| Método | Ruta | Acción |
|---|---|---|
| `GET` | `/api/admin/overview` | Estadísticas globales, `year` opcional |
| `GET` | `/api/admin/users` | Usuarios y métricas históricas |
| `GET` | `/api/admin/vehicles` | Todos los vehículos, filtro opcional `user_id` |
| `GET` | `/api/admin/maintenances` | Mantenimientos globales, filtros `user_id`, `vehicle_id`, `year` |

Un usuario normal recibe **403** y una solicitud sin autenticación recibe **401**. **No existen rutas administrativas de escritura**: un administrador no puede modificar vehículos ajenos a través de estas operaciones. Para asignar o retirar el rol, consulta [Panel de administración](ADMINISTRACION.md).

### 4.9. Comprobaciones de salud

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/health` | Comprueba la base de datos del Gateway. Devuelve 200 si responde y 503 si falla |
| `GET` | `/health/live` | El proceso del Gateway responde |
| `GET` | `/health/ready` | El proceso y la conexión a su base de datos responden |

## 5. Ejemplos de solicitudes JSON

Los ejemplos utilizan **datos ficticios**. Sustituye `vehicle_id`, `record_id` y `rule_id` por los identificadores que devuelvan tus propias respuestas.

### 5.1. Registro (`POST /api/auth/register`)

```json
{
  "full_name": "Persona de prueba",
  "email": "pruebas@example.org",
  "password": "ContrasenaLargaDePrueba123"
}
```

### 5.2. Vehículo (`POST /api/vehicles`)

```json
{
  "brand": "Seat",
  "model": "Ibiza",
  "year": 2021,
  "license_plate": "1234ABC",
  "current_mileage": 62000,
  "vehicle_type": "car",
  "fuel_type": "gasoline",
  "registration_date": "2021-05-10",
  "nickname": "Coche de pruebas",
  "notes": "Vehículo ficticio creado desde Swagger"
}
```

### 5.3. Mantenimiento (`POST /api/maintenances`)

```json
{
  "vehicle_id": 1,
  "maintenance_type": "oil_change",
  "date": "2026-11-20",
  "mileage": 62000,
  "description": "Cambio de aceite y filtro",
  "cost": "95.00",
  "workshop": "Taller de demostración",
  "products_used": "Aceite 5W-30",
  "parts_cost": "65.00",
  "labor_cost": "30.00"
}
```

### 5.4. Regla (`POST /api/rules`)

```json
{
  "vehicle_id": 1,
  "name": "Cambio de aceite anual",
  "maintenance_type": "oil_change",
  "interval_months": 12,
  "interval_kilometers": 15000,
  "last_performed_date": "2026-11-20",
  "last_performed_mileage": 62000,
  "reminder_days_before": 30,
  "is_active": true
}
```

Para generar la siguiente tarea: `POST /api/rules/{rule_id}/generate`.

### 5.5. Tarea manual (`POST /api/tasks`)

```json
{
  "vehicle_id": 1,
  "name": "Revisar neumáticos",
  "description": "Inspección de presión y dibujo",
  "due_date": "2027-02-01"
}
```

Para completarla (`PATCH /api/tasks/{task_id}/complete`):

```json
{
  "completed_date": "2027-02-01",
  "completed_mileage": 65000
}
```

### 5.6. Preferencias de avisos (`PUT /api/notifications/preferences`)

```json
{
  "email_enabled": false,
  "reminder_offsets_days": [30, 7, 1]
}
```

### 5.7. Consultas administrativas (solo `GET`)

```text
GET /api/admin/overview?year=2026
GET /api/admin/vehicles?user_id=2
GET /api/admin/maintenances?vehicle_id=5&year=2026
```

Estas consultas solo funcionan con un token administrativo válido.

## 6. Comprobar la integración con el frontend

1. Registra un usuario ficticio y crea un vehículo desde Swagger.
2. Abre `http://localhost:8081`, inicia sesión con **la misma cuenta** y entra en **Mis vehículos**.
3. Registra un mantenimiento desde el frontend y comprueba su aparición con `GET /api/maintenances` en Swagger.
4. Consulta `GET /api/statistics/summary` en el mismo periodo que las **Estadísticas** de la web.
5. Crea una regla o tarea desde Swagger y comprueba las vistas **Reglas periódicas**, **Próximas tareas** y **Calendario**.
6. Con una cuenta `admin`, consulta el panel global y verifica en Swagger las rutas `/api/admin/...`.

El frontend de producción envía sus peticiones a `/api/`, Nginx las reenvía al Gateway mediante `frontend/nginx.conf`. En desarrollo (`localhost:8080`), el JavaScript utiliza `http://localhost:8090/api` con CORS configurado en el Gateway.

## 7. Códigos HTTP y diagnóstico

| Código | Significado habitual |
|---|---|
| `200` / `201` / `204` | Consulta, creación o eliminación satisfactoria, respectivamente |
| `400` | Solicitud incorrecta (por ejemplo, contraseña anterior errónea) |
| `401` | Falta autenticación o el JWT es inválido/caducado |
| `403` | Acceso denegado por rol |
| `404` | Recurso inexistente o no perteneciente al usuario |
| `405` | Método HTTP no admitido (por ejemplo, escritura bajo `/api/admin`) |
| `409` | Conflicto, como un correo o matrícula ya registrados |
| `422` | Datos que no satisfacen los esquemas o validaciones |
| `429` | Límite temporal al probar el envío SMTP |
| `503` | Servicio dependiente no disponible o fallo/configuración ausente de SMTP |

Si Swagger muestra rutas antiguas, verifica que trabajas con el código actual y reconstruye el Gateway:

```powershell
docker compose up -d --build gateway-service
docker compose logs --tail 80 gateway-service
```

Para probar de forma automatizada las rutas y los permisos, consulta [Pruebas](testing.md) y [CI](ci.md). No ejecutes scripts end-to-end que escriben registros sobre una base de datos que quieras conservar.

## 8. Documentación complementaria

- [Frontend](frontend.md): comunicación con Gateway y vistas.
- [Administración](ADMINISTRACION.md): permisos y procedimiento para asignar el rol `admin`.
- [Docker y persistencia](docker.md): servicios, puertos, credenciales y arranque.
- [Pruebas automatizadas](testing.md): pruebas unitarias, integración y precauciones.
- [CI](ci.md): verificaciones de GitHub Actions.
