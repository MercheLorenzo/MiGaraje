# Dockerización, orquestación y optimización de MiGaraje

> Esta guía explica el [Compose local](../compose.yaml). Los hitos 4 y 5 usan archivos distintos para [la aplicación](../deploy/compose.production.yaml) y [PostgreSQL](../deploy/compose.db.yaml). Consulta la [memoria de CD](HITO4.md) y la [guía del Hito 5](HITO5_AWS.md) para el despliegue en AWS.

## 1. Objetivo y alcance

MiGaraje utiliza **Docker** para empaquetar seis servicios backend independientes y dos variantes de la aplicación web. **Docker Compose** orquesta su ejecución, las dependencias, las migraciones, la red privada entre contenedores y la persistencia PostgreSQL. Este mismo conjunto de contenedores se utilizó durante la demostración del **Hito 3 en AWS**, en una instancia EC2 aprovisionada con Terraform.

Los seis microservicios están implementados en **Python 3.12 y FastAPI**:

| Componente | Puerto interno | Función | Puerto accesible desde el anfitrión con Compose |
|---|---:|---|---|
| `vehicles-service` | 8000 | Gestión de vehículos | `127.0.0.1:8000` |
| `maintenance-service` | 8001 | Intervenciones e historial | `127.0.0.1:8001` |
| `maintenance-planning-service` | 8002 | Reglas, tareas y vencimientos | `127.0.0.1:8002` |
| `statistics-service` | 8003 | Consultas estadísticas | No publicado, red interna |
| `notifications-service` | 8004 | Avisos y preferencias | No publicado, red interna |
| `gateway-service` | 8090 | API pública, JWT, autorización y administración | `127.0.0.1:8090` |

Los puertos indicados para el anfitrión están vinculados a **loopback**: se accede a ellos desde el propio equipo, no desde otros equipos de la red por defecto. Los servicios se comunican mediante sus nombres DNS de Compose dentro de `migaraje-network`.

También se ejecutan:

- `frontend`: aplicación web para desarrollo, puerto `8080`, con Node.js y `live-server`.
- `frontend-production`: aplicación web para producción, puerto `8081`, con Nginx.
- `db`: PostgreSQL 17 (puerto `5432` ligado a `127.0.0.1`).
- `db-init`: preparación de las bases de datos lógicas.
- Cinco servicios auxiliares de migración: `vehicles-migrations`, `maintenance-migrations`, `planning-migrations`, `gateway-migrations` y `notifications-migrations`.

## 2. Dockerfiles y construcción de imágenes

Todos los servicios backend utilizan la imagen base `python:3.12-slim`, ejecutan Uvicorn y **no se ejecutan como root**. No obstante, la construcción no es idéntica en los seis servicios:

| Servicios | Dockerfile | Tipo de construcción | Usuario de ejecución |
|---|---|---|---|
| Vehicles, Maintenance, Planning | `services/<servicio>/Dockerfile` | Dos etapas: `builder` y `production` | Usuario `app` (UID 10001) |
| Gateway, Statistics, Notifications | `services/<servicio>/Dockerfile` | Una etapa `production` | Usuario `migaraje` |
| Frontend | `frontend/Dockerfile` | Dos objetivos alternativos: `development` y `production` | Depende de la imagen base |

### 2.1. Servicios originales: *multi-stage*

Los Dockerfiles de **Vehicles**, **Maintenance** y **Maintenance Planning**:

1. Copian `requirements.txt` e instalan dependencias en la etapa `builder`.
2. En `production`, copian las dependencias preparadas y el código de aplicación.
3. Incluyen `alembic.ini` y `alembic/` para ejecutar migraciones.
4. Utilizan `USER 10001:10001` y publican internamente el puerto correspondiente.

La separación de la instalación de dependencias y del código permite aprovechar la caché de capas cuando solo cambia el código Python.

### 2.2. Gateway, Statistics y Notifications

Estos tres Dockerfiles utilizan una **única etapa `production`** basada en `python:3.12-slim`: instalan dependencias, copian la aplicación y crean el usuario sin privilegios `migaraje`. Gateway y Notifications incorporan también sus migraciones Alembic. Statistics no necesita migraciones propias, pues consulta los otros servicios mediante HTTP.

Por tanto, el proyecto aplica *multi-stage* donde está implementado, pero **no debe afirmarse que los seis Dockerfiles backend son multi-stage**.

### 2.3. Desarrollo y producción del frontend

El Dockerfile del frontend contiene dos objetivos:

- **`development`**: `node:22-alpine`, `live-server@1.2.2`, con recarga durante el desarrollo, y el directorio `frontend/` se monta como volumen desde el anfitrión.
- **`production`**: `nginx:alpine`, copia `index.html`, `css/`, `js/`, `MiGaraje.png` y `nginx.conf`, pero no incorpora Node.js ni `live-server`.

Nginx sirve la aplicación y reenvía `/api/`, `/health`, `/health/live` y `/health/ready` al Gateway. Las rutas de navegación de la interfaz se resuelven desde `index.html`. Consulta la [configuración de Nginx](../frontend/nginx.conf).

Para ampliar la configuración del navegador, véase [Frontend](frontend.md).

## 3. Persistencia y arranque de los servicios

El servicio `db` utiliza **PostgreSQL 17** y conserva sus datos en el volumen nombrado `postgres_data` (montado en `/var/lib/postgresql/data`). Al ejecutar Compose por primera vez:

1. PostgreSQL arranca y pasa su prueba de salud `pg_isready`.
2. `db-init` comprueba y crea, **solo si faltan**, cinco bases de datos lógicas: `migaraje_vehicles`, `migaraje_maintenance`, `migaraje_planning`, `migaraje_gateway` y `migaraje_notifications`.
3. Los cinco contenedores de migraciones ejecutan `alembic upgrade head` en sus bases correspondientes.
4. Los servicios backend arrancan respetando las dependencias de Compose y sus comprobaciones de salud.
5. Los frontends pueden arrancar cuando sus servicios dependientes están disponibles.

La configuración también define una base de datos inicial `migaraje` mediante `POSTGRES_DB`, que no debe confundirse con las cinco bases lógicas de los servicios. El contenedor `statistics-service` no mantiene una base PostgreSQL propia.

Los contenedores `db-init` y de migración pueden aparecer en `docker compose ps -a` como **`Exited (0)`**: es normal, porque realizan una tarea de inicialización y terminan.

> **Conservación de datos:** `docker compose down` elimina contenedores y red, pero conserva el volumen `postgres_data`. **No utilices `docker compose down -v` con datos que quieras conservar.** La opción `-v` se utiliza en CI solamente sobre bases de datos desechables.

## 4. Red y controles de acceso

Compose crea la red `migaraje-network` (driver `bridge`) para comunicar los contenedores por sus nombres de servicio. Los backend internos utilizan `INTERNAL_API_KEY` para proteger las operaciones reservadas a la comunicación entre servicios, mientras que el **Gateway** ofrece las rutas REST de usuario bajo `/api/`, con autenticación JWT y comprobaciones de permisos y propiedad.

Puertos y accesos locales relevantes:

| Acceso | Dirección |
|---|---|
| Web de desarrollo | `http://localhost:8080` |
| Web de producción | `http://localhost:8081` |
| Gateway / Swagger UI | `http://localhost:8090/docs` |
| Gateway / estado | `http://localhost:8090/health/ready` |
| Vehicles / Swagger (diagnóstico local) | `http://localhost:8000/docs` |
| Maintenance / Swagger (diagnóstico local) | `http://localhost:8001/docs` |
| Planning / Swagger (diagnóstico local) | `http://localhost:8002/docs` |

Para probar operaciones de usuario debes utilizar **Swagger del Gateway**, no las API internas de los microservicios, y estas últimas pueden requerir credenciales internas. No se debe introducir `INTERNAL_API_KEY` en el navegador.

**Comunicación desde el navegador:**

- Desarrollo (`8080`): `frontend/js/app.js` solicita `http://localhost:8090/api`, con CORS permitido por el Gateway para el origen local de desarrollo.
- Producción (`8081`): las solicitudes a `/api/` son **del mismo origen** y Nginx las reenvía al Gateway usando su nombre en la red Compose. Este camino no depende de CORS entre frontend y Gateway.

La red Docker no sustituye al cortafuegos de la nube. En AWS, Terraform define además la VPC, las subredes y el grupo de seguridad, el acceso de laboratorio se documenta mediante Systems Manager en [Guía Terraform](../infra/terraform/aws/README.md).

## 5. Variables de entorno y secretos

Desde la raíz del proyecto, en **PowerShell**:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Sustituye los valores de ejemplo por valores locales propios. En particular:

- `POSTGRES_PASSWORD`: debe coincidir con la contraseña incluida en las cinco URL `*_DATABASE_URL` y en `DATABASE_URL`.
- `JWT_SECRET`: secreto largo y aleatorio para los tokens de usuario.
- `INTERNAL_API_KEY`: clave distinta de la anterior, para las llamadas internas.
- `VEHICLES_SERVICE_URL` y `PLANNING_SERVICE_URL`: deben utilizar los nombres de servicio de Compose.
- `SMTP_*`: opcionales, sin servidor SMTP, se mantienen los avisos dentro de la aplicación y no se configura el envío de correo.

El archivo **`.env` no se versiona**, `.env.example` contiene únicamente valores de ejemplo. Tampoco se versionan estados Terraform ni credenciales de AWS. No publiques contraseñas reales en capturas, commits o documentación.

## 6. Ejecución local con Docker Compose

Desde la carpeta raíz del repositorio:

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
```

Este arranque inicia los servicios definidos en `compose.yaml`, incluidos los dos frontends. Si solamente necesitas el frontend de producción y sus dependencias:

```powershell
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

Si necesitas desarrollar con recarga automática:

```powershell
docker compose up -d --build frontend
```

Consultas útiles:

```powershell
docker compose logs --tail 80 gateway-service
docker compose logs --tail 80 gateway-migrations
docker compose logs --tail 80 notifications-service
docker compose ps
```

Apagado sin borrar datos:

```powershell
docker compose down
```

La instalación parte de una base vacía y prepara el esquema con Alembic. No requiere copias de seguridad antiguas ni importa automáticamente volcados de datos. Para probarla, crea una cuenta y sigue el [ejemplo del primer vehículo](../README_GLOBAL.md#tu-primer-vehículo).

## 7. Salud y comprobaciones

Los seis backend incorporan comprobaciones de disponibilidad mediante `/health/ready`, y los dos frontends tienen pruebas de salud HTTP. En Compose:

- PostgreSQL: `pg_isready`.
- Backend: solicitud HTTP al puerto interno correspondiente.
- Frontend desarrollo: petición HTTP a `127.0.0.1:8080` dentro de su contenedor.
- Frontend producción: petición HTTP a Nginx por el puerto 80 interno.

Desde el anfitrión:

```powershell
Invoke-WebRequest -UseBasicParsing http://localhost:8081/
Invoke-WebRequest -UseBasicParsing http://localhost:8090/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8000/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8001/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8002/health/ready
```

Los puertos 8003 y 8004 no se publican al anfitrión: para comprobar sus estados, utiliza `docker compose ps` o ejecuta solicitudes HTTP **desde la red de contenedores**. Un contenedor `unhealthy` no se reinicia automáticamente solo por esa etiqueta, y `restart: unless-stopped` y los healthchecks tienen funciones diferentes.

## 8. Integración continua e imágenes de producción

El workflow [`MiGaraje CI`](../.github/workflows/ci.yml):

- Ejecuta `ruff check .`, `ruff format --check .` y `pytest` para **cada uno de los seis microservicios**, con Ruff obligatorio.
- Ejecuta **Hadolint** sobre los **siete Dockerfiles** (seis backend y frontend).
- Construye las **siete imágenes** con `docker build --target production`.
- Comprueba JavaScript/recursos del frontend.
- Arranca PostgreSQL y el conjunto de servicios en un entorno desechable y ejecuta tres conjuntos de pruebas HTTP, incluidas autenticación, permisos y administración.
- Publica las **siete imágenes** en GHCR solo cuando el workflow se ejecuta en `main` bajo las condiciones configuradas, y no publica imágenes desde ramas `feature/` ni Pull Requests.

Las imágenes publicadas siguen el patrón `ghcr.io/merchelorenzo/migaraje-<componente>:sha-<commit>`. La documentación detallada está en [CI](ci.md) y [Pruebas](testing.md).

## 9. Relación con Terraform y AWS

### Hito 4

En EC2, el despliegue descarga siete imágenes de GHCR por digest. Los proyectos `blue` y `green` utilizan el mismo PostgreSQL 17, que se ejecuta por separado y guarda los datos en `/mnt/migaraje-data/postgres`. El proxy Nginx del host escucha en `127.0.0.1:8081`. Solo se accedió a la aplicación mediante el túnel de Systems Manager. El [cambio de versión](evidencias_hito4/blue-green-y-deriva/README.md) mantuvo los datos de la cuenta de demostración y la [retirada](evidencias_hito4/retirada/README.md) eliminó el volumen temporal.

### Hito 3

La configuración Terraform de `infra/terraform/aws` aprovisionó, durante el experimento del Hito 3, una EC2 Ubuntu con Docker y un volumen **EBS gp3 cifrado**. La plantilla `templates/cloud-init.sh.tftpl` configura el directorio de datos de Docker bajo `/mnt/migaraje-data/docker`, de forma que el volumen de PostgreSQL también resida en el disco EBS, y arranca el **frontend de producción**, no el de desarrollo.

Los secretos de la instalación AWS se generan en la instancia y se guardan fuera del repositorio y de la configuración Terraform. El acceso de laboratorio está previsto mediante **SSM port forwarding**, no se supone que los puertos de aplicación sean públicos en Internet.

Tras completar las pruebas de infraestructura, deriva, reconciliación y bloqueo de estado, se ejecutó `terraform destroy`. **La instancia EC2 y el EBS de la práctica no están actualmente desplegados**, se conserva el bucket privado S3 del backend remoto para los siguientes hitos. Véanse la [memoria con evidencias](HITO3.md) y la [guía de infraestructura](../infra/terraform/aws/README.md).

### Contenedores durante el ensayo del Hito 5

El [estado en EC2](evidencias_hito5/aws/bd899b29/capturas/aws16_contenedoresHealthy.png) muestra siete contenedores del color activo y PostgreSQL compartido. Las cinco migraciones terminaron correctamente. El frontend se publica en loopback por el puerto 18081 o 28081. La entrada HTTPS de Nginx en la máquina dirige el tráfico al proxy local del puerto 8081. Para cerrar la instalación remota se sigue la [retirada de AWS](HITO5_AWS.md#13-cerrar-el-acceso-cuando-termine-la-evaluación). Detener el proyecto Compose del PC solo afecta al entorno local.

## 10. Decisiones y límites

- Aislar dependencias y mejorar la reproducibilidad mediante contenedores por servicio.
- Aplicar un usuario no privilegiado en todos los backend.
- Utilizar *multi-stage* en los tres servicios originales y objetivos alternativos de desarrollo/producción en el frontend.
- Usar cinco bases de datos lógicas en un único servidor PostgreSQL, separando las responsabilidades.
- Conservar la persistencia con volúmenes y gestionar los esquemas con Alembic.
- Centralizar las operaciones del navegador mediante el Gateway, con JWT y control de autorización.
- Distinguir las pruebas desechables de CI del entorno local con datos persistentes.
- Evitar presentar los resultados del Hito 3 como si hubiera una EC2 en ejecución permanente.

Para más información: [Frontend](frontend.md) - [Pruebas](testing.md) - [CI](ci.md) - [API REST y Swagger](API_REST_SWAGGER.md) - [Administración](ADMINISTRACION.md).
