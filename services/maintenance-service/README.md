# Maintenance Service

Microservicio de gestión de mantenimientos y reparaciones de **MiGaraje**, una aplicación cloud-native destinada a registrar las intervenciones realizadas en los vehículos y facilitar el seguimiento de sus costes e historial.

> MiGaraje dispone de **seis microservicios**, con un **Gateway** que autentica a los usuarios con JWT y aplica la separación de datos por propietario. `maintenance-service` ofrece una API **interna**, protegida por `X-Internal-Key` en Docker Compose. Para las operaciones de usuario se emplea el [Swagger público del Gateway](../../docs/API_REST_SWAGGER.md).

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

`maintenance-service` es un microservicio desarrollado con FastAPI que gestiona las intervenciones de mantenimiento y reparación asociadas a los vehículos registrados en MiGaraje.

Permite registrar y consultar intervenciones, almacenar información como la fecha, el kilometraje, el coste y los productos utilizados, y mantener un historial de las operaciones realizadas.

El servicio persiste sus propios datos en PostgreSQL y se comunica con `vehicles-service` cuando necesita comprobar que el vehículo al que se asocia una intervención existe.

## Funcionalidades

- Registrar intervenciones de mantenimiento o reparación.
- Consultar las intervenciones registradas.
- Consultar una intervención por su identificador.
- Consultar el historial de intervenciones de un vehículo.
- Modificar los datos de una intervención.
- Eliminar una intervención.
- Almacenar información sobre kilometraje, coste y productos utilizados.
- Validar los datos antes de persistirlos.
- Verificar la existencia del vehículo asociado mediante `vehicles-service`.
- Comprobar la disponibilidad del servicio y su conexión con la base de datos.

Las validaciones contemplan, entre otros aspectos, la prohibición de valores negativos para el kilometraje y los costes, así como la existencia del vehículo asociado. `products_used`, `workshop`, `parts_cost`, `labor_cost`, `part_brand`, `part_model` y `notes` son **opcionales** en el esquema actual.

## Tecnologías utilizadas

| Tecnología | Finalidad |
|---|---|
| Python 3.12 | Lenguaje de programación. |
| FastAPI | Desarrollo de la API REST. |
| Pydantic | Validación de datos. |
| SQLAlchemy | Acceso y persistencia de datos mediante ORM. |
| PostgreSQL 17 | Base de datos relacional. |
| Alembic | Gestión versionada de migraciones de la base de datos. |
| HTTP y JSON | Comunicación entre microservicios mediante API REST. |
| Pytest | Ejecución de pruebas automatizadas. |
| Ruff | Análisis estático, comprobación de estilo y detección de errores potenciales en el código Python. |
| Docker | Empaquetado y ejecución del microservicio en un contenedor. |

## Arquitectura y responsabilidades

Este microservicio es responsable de gestionar los datos de mantenimiento y reparación. Expone una API REST para las operaciones relacionadas con las intervenciones y utiliza SQLAlchemy para interactuar con PostgreSQL.

La aplicación separa las responsabilidades en capas:

- **API y rutas:** recepción de peticiones HTTP y devolución de respuestas.
- **Servicios:** implementación de la lógica de negocio.
- **Modelos y esquemas:** representación de las intervenciones y validación de datos.
- **Persistencia:** conexión e interacción con la base de datos.

Esta organización facilita el mantenimiento y permite evolucionar el servicio sin concentrar toda la lógica en los endpoints.

En Docker Compose utiliza la base lógica **`migaraje_maintenance`**, separada de las de vehículos, planificación, cuentas y notificaciones. El Gateway es responsable de comprobar la identidad y la **propiedad del vehículo** antes de exponer los mantenimientos mediante `/api/maintenances`. Las rutas internas usan `X-Internal-Key` cuando `INTERNAL_API_KEY` está configurada.

## Comunicación con otros microservicios

`maintenance-service` depende de `vehicles-service` para verificar la existencia de un vehículo antes de asociarle una intervención.

La comunicación se realiza mediante peticiones HTTP a la API REST de vehículos, sin consultar directamente sus tablas de PostgreSQL.

La URL base de vehículos se configura exactamente mediante **`VEHICLES_SERVICE_URL`**. En Docker Compose vale `http://vehicles-service:8000`, utilizando el DNS interno de Docker. En una ejecución directa desde el anfitrión suele ser `http://localhost:8000`, siempre que el servicio de vehículos esté iniciado.

En Docker Compose, los microservicios deben comunicarse utilizando el nombre del servicio y el puerto interno configurado en la red de Docker, no necesariamente la dirección `localhost`.

Si el servicio de vehículos no está disponible, `maintenance-service` contempla el error y puede responder con `503 Service Unavailable`. Si el vehículo no existe, devuelve un error de validación correspondiente.

## Ejecución local

Para ejecutar el microservicio fuera de Docker, es necesario disponer de Python, instalar las dependencias y configurar la conexión a PostgreSQL.

Desde el directorio del servicio:

```bash
cd services/maintenance-service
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

Configurar **`DATABASE_URL`** para apuntar a la base de datos de mantenimientos, **`VEHICLES_SERVICE_URL`** para localizar Vehicles y **`INTERNAL_API_KEY`** para proteger las rutas internas. Fuera de Docker, estas variables deben definirse en el entorno local o en el `.env` leído desde el directorio de ejecución. El archivo `.env` de la raíz no se carga automáticamente al arrancar manualmente desde `services/maintenance-service`. En Compose, `MAINTENANCE_DATABASE_URL` se asigna a la variable `DATABASE_URL` del contenedor.

La base de datos debe existir y tener aplicadas las migraciones correspondientes. Una vez preparada la configuración, iniciar el servidor:

```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

El servidor estará disponible en `http://localhost:8001`.

> **Nota:** la opción `--reload` está destinada al desarrollo local, no a un despliegue de producción.

## Ejecución con Docker

MiGaraje utiliza Docker Compose para coordinar los seis microservicios, PostgreSQL, el Gateway y los frontends. `db-init` crea las bases lógicas que falten y el contenedor **`maintenance-migrations`** ejecuta `alembic upgrade head` antes de iniciar Maintenance. La imagen `production` se ejecuta con un usuario sin privilegios.

Desde el directorio raíz del proyecto:

```bash
docker compose up -d --build
```

Para consultar el estado de los contenedores:

```bash
docker compose ps
```

Para consultar los logs de este microservicio:

```bash
docker compose logs -f maintenance-service
```

Para detener los servicios:

```bash
docker compose stop
```

No se recomienda eliminar volúmenes de datos al detener o reconstruir los contenedores.

## Acceso a la API

Con el servicio ejecutándose y el puerto `127.0.0.1:8001` publicado para diagnóstico local, estas son sus rutas. **Las rutas distintas de `/health...`, incluidas `/docs` y `/openapi.json`, requieren `X-Internal-Key` cuando está configurada `INTERNAL_API_KEY`**. Para probar operaciones de usuario desde Swagger, utiliza `http://localhost:8090/docs` y autentícate con un JWT, no introduzcas la clave interna en el navegador.

| Recurso | URL | Descripción |
|---|---|---|
| API | `http://localhost:8001` | Dirección base del servicio. |
| Swagger UI | `http://localhost:8001/docs` | Documentación interactiva para explorar y probar la API. |
| OpenAPI | `http://localhost:8001/openapi.json` | Especificación OpenAPI generada por FastAPI. |
| Salud | `http://localhost:8001/health` | Comprueba la conexión a su base mediante `SELECT 1`. |
| Disponibilidad del proceso | `http://localhost:8001/health/live` | Comprueba que el servicio está vivo. |
| Disponibilidad de la aplicación | `http://localhost:8001/health/ready` | Comprueba que la base de datos es accesible. |

## Endpoints

La API permite realizar las siguientes operaciones sobre las intervenciones:

| Método HTTP | Ruta | Operación |
|---|---|---|
| `POST` | `/maintenances` | Registrar una intervención de mantenimiento. |
| `GET` | `/maintenances` | Consultar las intervenciones registradas. |
| `GET` | `/maintenances/{maintenance_id}` | Consultar una intervención por su identificador. |
| `GET` | `/maintenances/vehicle/{vehicle_id}` | Consultar las intervenciones asociadas a un vehículo. |
| `PUT` | `/maintenances/{maintenance_id}` | Actualizar una intervención. |
| `DELETE` | `/maintenances/{maintenance_id}` | Eliminar una intervención. |

Las rutas anteriores son **internas**, y el Gateway expone sus equivalentes de usuario bajo `/api/maintenances`, previa comprobación de propiedad. Consulta los parámetros, los cuerpos de solicitud y las respuestas en el [Swagger del Gateway](../../docs/API_REST_SWAGGER.md), no dependas de acceder directamente al Swagger protegido del microservicio.

## Base de datos y migraciones

Este microservicio utiliza PostgreSQL 17 y la base lógica `migaraje_maintenance` para almacenar las intervenciones. La conexión de la aplicación utiliza **`DATABASE_URL`**, que en Compose se obtiene de `MAINTENANCE_DATABASE_URL` del `.env` raíz. Los datos se conservan en el volumen persistente `postgres_data`.

Alembic permite gestionar los cambios del esquema de la base de datos de manera versionada.

### Aplicación de migraciones en un entorno nuevo

1. Configurar `DATABASE_URL` para apuntar a la base de datos de mantenimientos.
2. Instalar las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

3. Aplicar las migraciones:

   ```bash
   python -m alembic upgrade head
   ```

Este paso debe realizarse antes de iniciar el microservicio en un entorno nuevo **si se ejecuta manualmente fuera de Compose**. En Docker Compose, `maintenance-migrations` aplica el esquema automáticamente, no es necesario repetirlo tras un arranque correcto.

### Generación de nuevas migraciones

Cuando se modifiquen los modelos de SQLAlchemy y sea necesario actualizar el esquema:

1. Modificar los modelos correspondientes.
2. Generar una migración:

   ```bash
   python -m alembic revision --autogenerate -m "descripcion_del_cambio"
   ```

3. Revisar el archivo generado en `alembic/versions/` y corregirlo manualmente si fuera necesario.
4. Aplicar la migración:

   ```bash
   python -m alembic upgrade head
   ```

### Consulta del estado

Consultar la revisión aplicada:

```bash
python -m alembic current
```

Consultar el historial de migraciones:

```bash
python -m alembic history
```

**Importante:** las migraciones generadas automáticamente deben revisarse antes de aplicarse. Se recomienda realizar una copia de seguridad antes de modificar el esquema de una base de datos con datos importantes. Las migraciones que ya se hayan aplicado en entornos compartidos no deben editarse, y los cambios posteriores deben introducirse mediante nuevas migraciones.

## Comprobaciones de salud

El microservicio dispone de tres endpoints para comprobar su estado:

- `/health` comprueba la conexión a la base propia en un máximo de 1,5 s. Devuelve 200 si responde y 503 si falla. Consulta [las sondas de salud](../../docs/health-checks.md) y los [logs JSON](../../docs/logs-json.md).
- `/health/live`: comprueba que el proceso está vivo.
- `/health/ready`: comprueba que el servicio puede acceder a la base de datos.

El endpoint de disponibilidad devuelve un estado satisfactorio cuando la conexión a la base de datos funciona. Si no puede acceder a ella, responde con un error HTTP `503 Service Unavailable`.

Estas comprobaciones permiten detectar problemas de disponibilidad y facilitan la supervisión operativa del servicio.

## Pruebas automatizadas

Las pruebas se ejecutan mediante Pytest. Incluyen operaciones CRUD, validaciones de datos, consulta del historial por vehículo, comprobación de la existencia del vehículo en `vehicles-service`, gestión de errores de comunicación, comprobaciones de salud y pruebas de migraciones sobre una base de datos SQLite temporal.

Para ejecutar la suite de pruebas desde el directorio del servicio:

```bash
python -m pytest -v
```

Las pruebas de migraciones verifican que una base de datos nueva puede inicializarse mediante Alembic sin modificar la base de datos de desarrollo.

La suite se ejecuta en [GitHub Actions](../../.github/workflows/ci.yml) con **pytest, Ruff lint y formato obligatorios**. Los totales de tests son variables al añadir casos nuevos, por lo que la ejecución CI vigente es la referencia. Consulta [Pruebas](../../docs/testing.md).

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
## Documentación relacionada

- [API REST pública y Swagger del Gateway](../../docs/API_REST_SWAGGER.md).
- [Docker Compose, persistencia y seguridad](../../docs/docker.md).
- [Pruebas e integración continua](../../docs/testing.md).
