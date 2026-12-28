# Maintenance Planning Service

Microservicio de planificación de mantenimientos de **MiGaraje**, encargado de definir revisiones periódicas, generar tareas y calcular los estados de vencimiento a partir de fechas y kilometraje.

> Forma parte de la arquitectura de **seis microservicios** y ofrece una API **interna** protegida por `X-Internal-Key` en Compose. El navegador utiliza las rutas `/api/rules` y `/api/tasks` del [Gateway](../../docs/API_REST_SWAGGER.md), que aplica autenticación JWT y propiedad de los recursos.

## Índice

- [Descripción](#descripción)
- [Funcionalidades](#funcionalidades)
- [Tecnologías utilizadas](#tecnologías-utilizadas)
- [Arquitectura y responsabilidades](#arquitectura-y-responsabilidades)
- [Comunicación con otros microservicios](#comunicación-con-otros-microservicios)
- [Ejecución local](#ejecución-local)
- [Ejecución con Docker](#ejecución-con-docker)
- [Acceso a la API](#acceso-a-la-api)
- [Endpoints](#endpoints)
- [Base de datos y migraciones](#base-de-datos-y-migraciones)
- [Comprobaciones de salud](#comprobaciones-de-salud)
- [Pruebas automatizadas](#pruebas-automatizadas)

## Descripción

`maintenance-planning-service` es un microservicio desarrollado con FastAPI que gestiona las reglas y las tareas de planificación de mantenimiento de los vehículos registrados en MiGaraje.

Su objetivo es facilitar el seguimiento de los mantenimientos periódicos, teniendo en cuenta criterios como el tiempo transcurrido y el kilometraje. De esta forma, permite definir cuándo corresponde realizar determinadas operaciones y organizar las tareas de mantenimiento asociadas a cada vehículo.

El servicio utiliza PostgreSQL para persistir sus datos y SQLAlchemy para interactuar con la base de datos. Alembic permite gestionar de forma versionada los cambios en el esquema.

## Funcionalidades

- Registrar reglas de mantenimiento para un vehículo.
- Consultar las reglas de mantenimiento registradas.
- Definir intervalos de mantenimiento por días, meses o kilómetros.
- Almacenar información sobre la última realización de un mantenimiento, incluida su fecha y kilometraje.
- Configurar con cuánta antelación se desea recibir un aviso.
- Activar o desactivar reglas de mantenimiento.
- Gestionar tareas de mantenimiento asociadas a las reglas.
- Persistir las reglas y tareas en PostgreSQL.
- Validar los datos antes de almacenarlos.
- Comprobar la disponibilidad del servicio y su conexión con la base de datos.
- Generar de forma idempotente la siguiente tarea de una regla mediante `POST /maintenance-rules/{rule_id}/generate`.
- Calcular y actualizar los estados de tareas `pending`, `upcoming`, `overdue` y `completed` usando las fechas y el kilometraje actual obtenido de `vehicles-service`.
- Consultar tareas filtradas por `vehicle_id` y `status`, consultar, editar, borrar y completar tareas.
- Al completar una tarea vinculada a una regla activa, actualizar la última realización y generar la siguiente tarea de mantenimiento cuando proceda.

Las reglas permiten representar operaciones periódicas como el cambio de aceite, la sustitución de filtros o las revisiones del vehículo.

**Estado implementado:** la clasificación automática de tareas próximas/vencidas y su actualización al consultar la API ya están desarrolladas y probadas. La **generación de avisos** corresponde a `notifications-service`, que consulta planificación y vehículos, este servicio no envía correos por sí mismo. La primera tarea de una regla se solicita mediante `generate`, y al completar una tarea vinculada a una regla activa se genera la siguiente cuando procede.

## Tecnologías utilizadas

| Tecnología | Finalidad |
|---|---|
| Python 3.12 | Lenguaje de programación. |
| FastAPI | Desarrollo de la API REST. |
| Pydantic | Validación de datos de entrada y salida. |
| SQLAlchemy | Acceso y persistencia de datos mediante ORM. |
| PostgreSQL 17 | Base de datos relacional. |
| Alembic | Gestión versionada de migraciones de la base de datos. |
| HTTP y JSON | Comunicación entre microservicios mediante API REST. |
| Pytest | Ejecución de pruebas automatizadas. |
| Ruff | Análisis estático, comprobación de estilo y detección de errores potenciales en el código Python. |
| Docker | Empaquetado y ejecución del microservicio en un contenedor. |
| Docker Compose | Coordinación de los microservicios y la infraestructura local. |

## Arquitectura y responsabilidades

Este microservicio es responsable de gestionar las reglas y las tareas relacionadas con la planificación de los mantenimientos. Expone una API REST para las operaciones disponibles y utiliza SQLAlchemy para interactuar con PostgreSQL.

La aplicación organiza sus responsabilidades en capas:

- **API y rutas:** recepción de peticiones HTTP y devolución de respuestas.
- **Servicios:** implementación de la lógica de negocio.
- **Modelos y esquemas:** representación de las reglas y tareas, y validación de datos.
- **Persistencia:** configuración de la conexión y acceso a la base de datos.

Esta separación facilita el mantenimiento, las pruebas y la evolución independiente del servicio.

### Modelo de datos

El servicio contempla dos entidades principales:

- **MaintenanceRule:** representa una regla de mantenimiento asociada a un vehículo, con información sobre el tipo de operación, sus intervalos, la última realización y la configuración de avisos.
- **MaintenanceTask:** representa una tarea de mantenimiento vinculada a una regla, permitiendo organizar las operaciones que deben realizarse.

Las tareas mantienen una relación con sus reglas de mantenimiento mediante una clave foránea. También pueden ser manuales (sin `rule_id`) y deben indicar al menos **`due_date` o `due_mileage`**. Los estados de las tareas se refrescan al consultar los listados y el detalle, y una indisponibilidad de Vehicles puede producir un error `503` si impide calcular un vencimiento por kilómetros.

## Comunicación con otros microservicios

`maintenance-planning-service` forma parte de una arquitectura de seis microservicios. En el flujo implementado, consulta principalmente a **`vehicles-service`** mediante HTTP, para verificar la existencia de vehículos y obtener su kilometraje. El Gateway es el punto de entrada del navegador, mientras que **`notifications-service`** consume la información de planificación para generar recordatorios.

- **`vehicles-service`:** gestiona los vehículos registrados y constituye la referencia para asociar las reglas de mantenimiento a un vehículo.
- **`maintenance-service`:** registra intervenciones e historial. Es un servicio funcionalmente relacionado, pero no se presupone que una intervención registrada en él complete automáticamente una tarea de planificación.

La comunicación entre microservicios se realiza mediante interfaces HTTP/REST cuando sea necesaria. Cada servicio mantiene sus propias responsabilidades y no debe acceder directamente a las tablas de la base de datos de otro microservicio.

La URL del servicio de vehículos y las demás conexiones necesarias se configuran mediante variables de entorno. En Docker Compose, los servicios deben comunicarse utilizando los nombres de los servicios y sus puertos internos.

La integración HTTP entre vehículos, mantenimiento y planificación se verifica en `scripts/integration_tests.py`, y los flujos de Gateway, tareas por kilometraje y notificaciones se comprueban en `scripts/e2e_gateway.py` y en las pruebas automatizadas del servicio.

## Ejecución local

Para ejecutar el microservicio fuera de Docker es necesario disponer de Python, instalar las dependencias y configurar el acceso a PostgreSQL.

Desde el directorio raíz del proyecto:

```powershell
cd services/maintenance-planning-service
```

Crear y activar un entorno virtual en Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
pip install -r requirements.txt
```

**Importante:** al ejecutar **este servicio fuera de Docker**, la variable que lee la aplicación es **`DATABASE_URL`**, no `PLANNING_DATABASE_URL`. Configura `DATABASE_URL` para que apunte a la base de datos `migaraje_planning`, además de `VEHICLES_SERVICE_URL` y, si vas a proteger las rutas internas, `INTERNAL_API_KEY`. Un `.env` en la raíz del repositorio no se carga automáticamente al ejecutar desde el directorio del servicio.

**En Docker Compose es distinto:** el archivo `.env` raíz contiene `PLANNING_DATABASE_URL`, que `compose.yaml` asigna a **`DATABASE_URL` dentro del contenedor**. En ambos casos la base debe existir y tener aplicadas las migraciones correspondientes.

Aplicar las migraciones:

```powershell
python -m alembic upgrade head
```

Iniciar el servidor:

```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8002
```

El servicio estará disponible en `http://localhost:8002`.

> **Nota:** la opción `--reload` está destinada al desarrollo local, no a un despliegue de producción.

## Ejecución con Docker

MiGaraje utiliza Docker Compose para coordinar los microservicios y la infraestructura necesaria. La configuración se encuentra en el archivo `compose.yaml`, situado en el directorio raíz del proyecto.

Desde dicho directorio, ejecutar:

```powershell
docker compose -f compose.yaml up -d --build
```

Para consultar el estado de los contenedores:

```powershell
docker compose -f compose.yaml ps
```

Para consultar los logs de este microservicio:

```powershell
docker compose -f compose.yaml logs -f maintenance-planning-service
```

Para reconstruir únicamente la imagen del microservicio después de modificar su código o sus dependencias:

```powershell
docker compose -f compose.yaml up -d --build maintenance-planning-service
```

Para detener los servicios:

```powershell
docker compose -f compose.yaml stop
```

> **Importante:** detener o reconstruir los contenedores no requiere eliminar los volúmenes de PostgreSQL. No se debe utilizar `docker compose down -v` para las operaciones habituales de desarrollo, ya que podría eliminar los datos persistidos.

## Acceso a la API

Con el servicio ejecutándose, Compose publica el puerto **`127.0.0.1:8002`** para diagnóstico local. **Las rutas de negocio, así como `/docs` y `/openapi.json`, requieren `X-Internal-Key` cuando `INTERNAL_API_KEY` está configurada**. Para probar las operaciones autenticadas de usuario, utiliza el Swagger del Gateway (`http://localhost:8090/docs`) en vez del Swagger interno.

| Recurso | URL | Descripción |
|---|---|---|
| API | `http://localhost:8002` | Dirección base del servicio. |
| Swagger UI | `http://localhost:8002/docs` | Documentación interactiva para explorar y probar la API. |
| OpenAPI | `http://localhost:8002/openapi.json` | Especificación OpenAPI generada por FastAPI. |
| Salud | `http://localhost:8002/health` | Comprueba la conexión a su base mediante `SELECT 1`. |
| Disponibilidad del proceso | `http://localhost:8002/health/live` | Comprueba que el servicio está vivo. |
| Disponibilidad de la aplicación | `http://localhost:8002/health/ready` | Comprueba que la base de datos es accesible. |

La documentación de Swagger permite consultar los parámetros, los esquemas de datos y las respuestas de los endpoints disponibles.

## Endpoints

La API proporciona operaciones relacionadas con las reglas y las tareas de mantenimiento.

Entre las operaciones disponibles para las reglas se encuentran:

| Método HTTP | Ruta | Operación |
|---|---|---|
| `POST` | `/maintenance-rules` | Crear una regla de mantenimiento. |
| `GET` | `/maintenance-rules` | Consultar las reglas de mantenimiento. |
| `GET` | `/maintenance-rules/{rule_id}` | Consultar una regla por su identificador. |
| `PUT` | `/maintenance-rules/{rule_id}` | Actualizar una regla de mantenimiento. |
| `DELETE` | `/maintenance-rules/{rule_id}` | Eliminar una regla de mantenimiento. |
| `POST` | `/maintenance-rules/{rule_id}/generate` | Generar, o reutilizar si ya existe, la siguiente tarea activa de esa regla. |

El servicio también proporciona operaciones sobre las tareas de mantenimiento:

| Método HTTP | Ruta | Operación |
|---|---|---|
| `POST` | `/maintenance-tasks` | Crear una tarea de mantenimiento. |
| `GET` | `/maintenance-tasks` | Consultar las tareas de mantenimiento. |
| `GET` | `/maintenance-tasks/{task_id}` | Consultar una tarea por su identificador. |
| `PUT` | `/maintenance-tasks/{task_id}` | Editar una tarea no completada. |
| `PATCH` | `/maintenance-tasks/{task_id}/complete` | Completar una tarea y actualizar su regla cuando proceda. |
| `DELETE` | `/maintenance-tasks/{task_id}` | Eliminar una tarea. |

`GET /maintenance-tasks` acepta **`?vehicle_id=...`** y **`?status=pending|upcoming|overdue|completed`**, y `GET /maintenance-rules` acepta `?vehicle_id=...`.

Estas rutas internas requieren `X-Internal-Key` en Compose. El Gateway expone operaciones equivalentes bajo `/api/rules` y `/api/tasks` con autorización por JWT y comprobación de propiedad, sus esquemas y ejemplos están disponibles en la [guía REST/Swagger](../../docs/API_REST_SWAGGER.md).

## Base de datos y migraciones

Este microservicio utiliza PostgreSQL para almacenar reglas y tareas, donde el **nombre de variable leído por el servicio es `DATABASE_URL`**. En Compose, esa variable recibe el contenido de `PLANNING_DATABASE_URL` configurada en el `.env` de la raíz.

Dentro del entorno Docker Compose, la base de datos lógica utilizada por este servicio es `migaraje_planning`. El proceso se inicia con `DATABASE_URL=${PLANNING_DATABASE_URL}` y los cambios de esquema se aplican automáticamente con el contenedor **`planning-migrations`** antes de arrancar la API.

La infraestructura utiliza una instancia de PostgreSQL con varias bases de datos lógicas para separar los datos de los microservicios. Esta configuración simplifica el entorno de desarrollo sin eliminar la separación de responsabilidades entre los servicios.

### Aplicación de migraciones en un entorno nuevo

1. Configurar **`DATABASE_URL`** con la conexión a `migaraje_planning` (para ejecución manual, Compose traduce la variable `PLANNING_DATABASE_URL` del `.env` raíz).
2. Crear la base de datos `migaraje_planning` si todavía no existe.
3. Instalar las dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

4. Aplicar las migraciones:

   ```powershell
   python -m alembic upgrade head
   ```

Este paso debe realizarse antes de utilizar el servicio en un entorno nuevo.

En la ejecución normal de **Docker Compose no es necesario aplicar manualmente estas migraciones**: el servicio `planning-migrations` ejecuta `alembic upgrade head` antes de iniciar la API. Comprueba su resultado con `docker compose ps -a` o `docker compose logs planning-migrations`, donde un estado `Exited (0)` de ese contenedor es correcto.

### Generación de nuevas migraciones

Cuando se modifiquen los modelos de SQLAlchemy y sea necesario actualizar el esquema:

1. Modificar los modelos correspondientes.
2. Generar una migración:

   ```powershell
   python -m alembic revision --autogenerate -m "descripcion_del_cambio"
   ```

3. Revisar el archivo generado en `alembic/versions/` y corregirlo manualmente si fuera necesario.
4. Aplicar la migración:

   ```powershell
   python -m alembic upgrade head
   ```

### Consulta del estado

Consultar la revisión aplicada:

```powershell
python -m alembic current
```

Consultar el historial de migraciones:

```powershell
python -m alembic history
```

**Importante:** las migraciones generadas automáticamente deben revisarse antes de aplicarse. Se recomienda realizar una copia de seguridad antes de modificar el esquema de una base de datos con datos importantes. Las migraciones ya aplicadas en entornos compartidos no deben editarse, y los cambios posteriores deben introducirse mediante nuevas migraciones.

## Comprobaciones de salud

El microservicio dispone de tres endpoints para comprobar su estado:

- `/health` comprueba la conexión a la base propia en un máximo de 1,5 s. Devuelve 200 si responde y 503 si falla. Consulta [las sondas de salud](../../docs/health-checks.md) y los [logs JSON](../../docs/logs-json.md).
- `/health/live`: comprueba que el proceso está vivo.
- `/health/ready`: comprueba que el servicio puede acceder a la base de datos.

El endpoint de disponibilidad permite comprobar si la aplicación está preparada para atender peticiones que requieren acceso a PostgreSQL. Si la base de datos no está disponible, debe devolver un error HTTP `503 Service Unavailable`.

Estas comprobaciones facilitan la detección de problemas operativos y pueden utilizarse en la supervisión de los contenedores.

## Pruebas automatizadas

Las pruebas se ejecutan mediante Pytest y permiten comprobar el comportamiento del microservicio de forma automatizada.

La suite de pruebas desarrollada contempla la validación de las operaciones del servicio, los modelos de datos y la lógica relacionada con las reglas y las tareas de mantenimiento.

Para ejecutar las pruebas desde el directorio del microservicio:

```powershell
python -m pytest -v
```

También se pueden ejecutar desde el directorio raíz indicando la ruta del servicio:

```powershell
python -m pytest -v services/maintenance-planning-service/tests
```

Las pruebas de migraciones pueden ejecutarse sobre una base de datos SQLite temporal para verificar que el esquema puede inicializarse mediante Alembic sin modificar la base de datos de desarrollo.

La suite incluye regresiones de clasificación por kilometraje, migraciones y comunicación con Vehicles. **GitHub Actions** ejecuta pytest, `ruff check .` y `ruff format --check .` para este servicio en cada push a ramas `feature/**` y al abrir una PR hacia `main`. Los totales vigentes de pruebas se consultan en las [ejecuciones CI](../../.github/workflows/ci.yml) en lugar de fijar un recuento histórico.

## Calidad del código

El proyecto utiliza [Ruff](https://docs.astral.sh/ruff/) para realizar comprobaciones estáticas del código Python, detectar posibles errores y mantener un estilo de código consistente.

Desde el directorio del microservicio, se pueden ejecutar las siguientes comprobaciones:

```bash
ruff check .
```

Para comprobar que los archivos siguen el formato establecido:

```bash
ruff format --check .
```

Si se desea aplicar automáticamente el formato:

```bash
ruff format .
```

Estas comprobaciones complementan las pruebas automatizadas y ayudan a mantener la calidad y legibilidad del código.
## Integración con el Hito 3 y documentación relacionada

- [API pública del Gateway y Swagger](../../docs/API_REST_SWAGGER.md).
- [Pruebas unitarias y de integración](../../docs/testing.md).
- [Docker Compose y persistencia](../../docs/docker.md).
- [Infraestructura Terraform y reconciliación](../../docs/HITO3.md).
