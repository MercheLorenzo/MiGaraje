# Vehicles Service

Microservicio de gestión de vehículos de **MiGaraje**, una aplicación cloud-native destinada a facilitar el registro y la gestión de vehículos personales, así como el seguimiento de su mantenimiento.

> Este servicio forma parte de una arquitectura de **seis microservicios**. Su API de negocio es **interna** y se protege con `X-Internal-Key` en Docker Compose. Para registrar usuarios y gestionar sus vehículos desde Swagger se utiliza la **[API pública del Gateway](../../docs/API_REST_SWAGGER.md)**, accesible en `http://localhost:8090/docs`.

## Índice

- [Descripción](#descripción)
- [Funcionalidades](#funcionalidades)
- [Tecnologías utilizadas](#tecnologías-utilizadas)
- [Arquitectura y responsabilidades](#arquitectura-y-responsabilidades)
- [Ejecución local](#ejecución-local)
- [Ejecución con Docker](#ejecución-con-docker)
- [Acceso a la API](#acceso-a-la-api)
- [Endpoints](#endpoints)
- [Base de datos y migraciones](#base-de-datos-y-migraciones)
- [Comprobaciones de salud](#comprobaciones-de-salud)
- [Pruebas automatizadas](#pruebas-automatizadas)

## Descripción

`vehicles-service` es un microservicio desarrollado con FastAPI que se encarga de gestionar los vehículos registrados en MiGaraje.

Proporciona una API REST para realizar operaciones sobre los vehículos y persiste su información en una base de datos PostgreSQL. Otros microservicios pueden utilizar esta API para consultar la información necesaria sin acceder directamente a la base de datos de vehículos.

## Funcionalidades

- Registrar nuevos vehículos.
- Consultar los vehículos registrados.
- Consultar un vehículo por su identificador.
- Modificar los datos de un vehículo.
- Eliminar un vehículo.
- Validar los datos recibidos antes de persistirlos.
- Comprobar la disponibilidad del servicio y su conexión con la base de datos.
- Guardar atributos adicionales como tipo de vehículo, combustible, fecha de matriculación, kilometraje, apodo y notas.

Entre las validaciones contempladas se encuentran la matrícula, el año del vehículo y el kilometraje, así como la prevención de matrículas duplicadas.

## Tecnologías utilizadas

| Tecnología | Finalidad |
|---|---|
| Python 3.12 | Lenguaje de programación. |
| FastAPI | Desarrollo de la API REST. |
| Pydantic | Validación de datos. |
| SQLAlchemy | Acceso y persistencia de datos mediante ORM. |
| PostgreSQL 17 | Base de datos relacional. |
| Alembic | Gestión versionada de migraciones de la base de datos. |
| Pytest | Ejecución de pruebas automatizadas. |
| Ruff | Análisis estático, comprobación de estilo y detección de errores potenciales en el código Python. |
| Docker | Empaquetado y ejecución del microservicio en un contenedor. |

## Arquitectura y responsabilidades

Este microservicio mantiene la responsabilidad de gestionar los datos de los vehículos. Expone sus operaciones mediante una API REST y utiliza SQLAlchemy para interactuar con PostgreSQL.

La aplicación se organiza en capas para separar las responsabilidades:

- **API y rutas:** recepción de peticiones HTTP y devolución de respuestas.
- **Servicios:** implementación de la lógica de negocio.
- **Modelos y esquemas:** representación de las entidades y validación de los datos.
- **Persistencia:** conexión e interacción con la base de datos.

La separación en capas facilita el mantenimiento, las pruebas y la evolución independiente del servicio.

### Integración y control de acceso

- El **Gateway** (`gateway-service`) es el punto de entrada público de MiGaraje: autentica con JWT y garantiza que cada persona accede únicamente a sus vehículos.
- `vehicles-service` mantiene la API REST interna y su propia base lógica, **`migaraje_vehicles`**, dentro de PostgreSQL 17.
- En el entorno Compose, las solicitudes a rutas de negocio necesitan la cabecera **`X-Internal-Key`** con el valor `INTERNAL_API_KEY`. Los endpoints `/health...` no la requieren.
- Aunque Compose publique el puerto **`127.0.0.1:8000`** para diagnóstico, el puerto no está expuesto por defecto a otros equipos de la red, y el servicio no debe ofrecerse directamente a Internet.

La comunicación interna se realiza por nombre de servicio (`http://vehicles-service:8000`) en la red Docker. No se debe incorporar `INTERNAL_API_KEY` al frontend ni compartirla en capturas o documentación.

## Ejecución local

Para ejecutar el microservicio fuera de Docker, es necesario disponer de Python, instalar las dependencias y configurar la conexión a PostgreSQL.

Desde el directorio del servicio:

```bash
cd services/vehicles-service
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

Configurar **`DATABASE_URL`** para que apunte a la base de datos de vehículos. Si se ejecuta fuera de Docker, la aplicación lee variables de entorno o un `.env` situado en el **directorio desde el que se inicia**; el `.env` de la raíz del proyecto no se carga automáticamente al iniciar desde `services/vehicles-service`. Configurar también `INTERNAL_API_KEY` en los entornos que requieran protección de las rutas internas.

La base de datos debe existir y tener aplicadas las migraciones correspondientes. En Docker Compose, el valor de `VEHICLES_DATABASE_URL` del `.env` raíz se transmite al contenedor con el nombre **`DATABASE_URL`**.

Una vez preparada la base de datos, iniciar el servidor:

```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

El servidor estará disponible en `http://localhost:8000`.

> **Nota:** la opción `--reload` está destinada al desarrollo local, no a un despliegue de producción.

## Ejecución con Docker

MiGaraje utiliza Docker Compose para coordinar los **seis** microservicios, PostgreSQL, el Gateway y las dos variantes del frontend. El contenedor `db-init` comprueba las bases lógicas y `vehicles-migrations` ejecuta **`alembic upgrade head`** antes del arranque del servicio, no es necesario aplicar las migraciones manualmente después de un arranque correcto de Compose.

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
docker compose logs -f vehicles-service
```

Para detener los servicios:

```bash
docker compose stop
```

No se recomienda eliminar volúmenes de datos al detener o reconstruir los contenedores.

## Acceso a la API

Con el servicio ejecutándose y el puerto ligado a `127.0.0.1` por Docker Compose, las siguientes direcciones identifican sus rutas. **Importante:** en el entorno protegido con `INTERNAL_API_KEY`, también `/docs` y `/openapi.json` pueden responder `401` si se consultan directamente sin la cabecera interna. La documentación interactiva recomendada para la profesora es la del **Gateway** (`http://localhost:8090/docs`), que utiliza JWT.

| Recurso | URL | Descripción |
|---|---|---|
| API | `http://localhost:8000` | Dirección base del servicio. |
| Swagger UI | `http://localhost:8000/docs` | Documentación interactiva para explorar y probar la API. |
| OpenAPI | `http://localhost:8000/openapi.json` | Especificación OpenAPI generada por FastAPI. |
| Salud | `http://localhost:8000/health` | Comprueba la conexión a su base mediante `SELECT 1`. |
| Disponibilidad del proceso | `http://localhost:8000/health/live` | Comprueba que el servicio está vivo. |
| Disponibilidad de la aplicación | `http://localhost:8000/health/ready` | Comprueba que la base de datos es accesible. |

## Endpoints

La API permite realizar las siguientes operaciones sobre los vehículos:

| Método HTTP | Ruta | Descripción |
|---|---|---|
| `POST` | `/vehicles` | Registrar un vehículo. |
| `GET` | `/vehicles` | Consultar los vehículos registrados. |
| `GET` | `/vehicles/{vehicle_id}` | Consultar un vehículo por su identificador. |
| `PUT` | `/vehicles/{vehicle_id}` | Actualizar un vehículo. |
| `DELETE` | `/vehicles/{vehicle_id}` | Eliminar un vehículo. |

Las rutas de negocio requieren `X-Internal-Key` cuando el servicio tiene configurada `INTERNAL_API_KEY`. Su equivalente **público y autorizado por propietario** se expone como `/api/vehicles` y `/api/vehicles/{vehicle_id}` a través del Gateway. Los parámetros, cuerpos de solicitud y esquemas de esas operaciones se pueden consultar en [Swagger del Gateway](../../docs/API_REST_SWAGGER.md) sin revelar la clave interna.

## Base de datos y migraciones

Este microservicio utiliza PostgreSQL 17 y la base lógica `migaraje_vehicles` para almacenar los vehículos. La conexión de la aplicación se configura mediante `DATABASE_URL` (en Compose procede de `VEHICLES_DATABASE_URL` del `.env` raíz). La instancia PostgreSQL y el volumen nombrado `postgres_data` se comparten físicamente con los demás servicios que requieren persistencia, pero cada servicio tiene su base lógica.

Este microservicio utiliza [Alembic](https://alembic.sqlalchemy.org/) para gestionar los cambios en el esquema de la base de datos y mantener un historial de las migraciones aplicadas.

Alembic permite versionar los cambios del esquema de la base de datos y aplicar las migraciones de forma controlada.

### Aplicación de migraciones en un entorno nuevo

Para inicializar la base de datos en un entorno nuevo, sigue estos pasos:

1. Configurar `DATABASE_URL` en el entorno de ejecución o en un `.env` local del servicio, indicando la URL de la base `migaraje_vehicles`. Si se utiliza el `compose.yaml` de la raíz, el contenedor `vehicles-migrations` realiza estos pasos automáticamente.

2. Instalar las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

3. Aplicar las migraciones:

   ```bash
   python -m alembic upgrade head
   ```

Este comando debe ejecutarse antes de iniciar el microservicio por primera vez. Alembic creará las tablas e índices definidos en el historial de migraciones.

### Generación de nuevas migraciones

Cuando se modifiquen los modelos de SQLAlchemy y sea necesario actualizar el esquema:

1. Modificar los modelos de SQLAlchemy correspondientes.

2. Generar una migración:

   ```bash
   python -m alembic revision --autogenerate -m "descripcion_del_cambio"
   ```

3. Revisar el archivo generado en `alembic/versions/` y corregirlo manualmente si fuera necesario.

4. Aplicar la migración:

   ```bash
   python -m alembic upgrade head
   ```

### Consulta del estado de las migraciones

Para consultar la revisión actualmente aplicada en la base de datos:

```bash
python -m alembic current
```

Para consultar el historial de migraciones disponibles:

```bash
python -m alembic history
```

**Importante:** Antes de aplicar una migración, es necesario revisar su contenido. Se recomienda realizar una copia de seguridad de los datos antes de efectuar cambios en el esquema de una base de datos existente. Las migraciones que ya se hayan aplicado en entornos compartidos no deben modificarse, y cualquier cambio posterior debe introducirse mediante una nueva migración.

## Comprobaciones de salud

El microservicio dispone de tres endpoints para comprobar su estado:

- `/health` comprueba la conexión a la base propia en un máximo de 1,5 s. Devuelve 200 si responde y 503 si falla. Consulta [las sondas de salud](../../docs/health-checks.md) y los [logs JSON](../../docs/logs-json.md).
- `/health/live`: comprueba que el proceso está vivo.
- `/health/ready`: comprueba que el servicio puede acceder a la base de datos.

El endpoint de disponibilidad devuelve un estado satisfactorio cuando la conexión a la base de datos funciona. Si no puede acceder a ella, responde con un error HTTP `503 Service Unavailable`.

Estas comprobaciones pueden utilizarse para supervisar el estado del servicio y facilitar la detección de problemas operativos.

## Pruebas automatizadas

Las pruebas se ejecutan mediante Pytest. Incluyen comprobaciones de las operaciones CRUD, validaciones de datos, gestión de recursos inexistentes, comprobaciones de salud y pruebas de las migraciones sobre una base de datos SQLite temporal.

Para ejecutar la suite de pruebas desde el directorio del servicio:

```bash
python -m pytest -v
```

Las pruebas de migraciones verifican que una base de datos nueva puede inicializarse mediante Alembic sin depender de la base de datos de desarrollo.

La suite se ejecuta también en **GitHub Actions**, junto con `ruff check .` y `ruff format --check .`. Los totales de pruebas pueden variar al incorporar casos nuevos, el resultado vigente debe comprobarse en el [workflow CI](../../.github/workflows/ci.yml) y en [la documentación de pruebas](../../docs/testing.md).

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

- [API pública REST y Swagger del Gateway](../../docs/API_REST_SWAGGER.md).
- [Docker Compose, puertos y persistencia](../../docs/docker.md).
- [Pruebas automatizadas y CI](../../docs/testing.md).
