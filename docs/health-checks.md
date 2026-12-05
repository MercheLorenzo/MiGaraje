# Comprobaciones de salud (*health checks*) - MiGaraje

> **Versión:** Hito 3, arquitectura de seis microservicios. Configuración de referencia: [`compose.yaml`](../compose.yaml) y los archivos `app/main.py` de cada servicio. Esta guía describe el entorno Docker Compose local, no garantiza que exista actualmente una instancia AWS activa.

## 1. Objetivo

MiGaraje emplea comprobaciones HTTP de disponibilidad y condiciones de dependencia en Docker Compose para iniciar los contenedores en orden y detectar servicios que no estén preparados. **Una respuesta saludable no equivale por sí sola a una prueba funcional completa**: para comprobar registro, mantenimiento, autorización y estadísticas se utilizan los tests de [testing.md](testing.md).

## 2. Endpoints disponibles en los microservicios

| Servicio | Puerto interno | `/health` | `/health/live` | `/health/ready` | ¿Se publica en el anfitrión? |
|---|---:|---|---|---|---|
| `vehicles-service` | 8000 | Sí | Sí | Sí, comprueba PostgreSQL | Sí, `127.0.0.1:8000` |
| `maintenance-service` | 8001 | Sí | Sí | Sí, comprueba PostgreSQL | Sí, `127.0.0.1:8001` |
| `maintenance-planning-service` | 8002 | Sí | Sí | Sí, comprueba PostgreSQL | Sí, `127.0.0.1:8002` |
| `statistics-service` | 8003 | No | Sí | Sí, servicio sin BD propia | No, solo red de Compose |
| `notifications-service` | 8004 | No | Sí | Sí, comprueba PostgreSQL | No, solo red de Compose |
| `gateway-service` | 8090 | No | Sí | Sí, comprueba PostgreSQL | Sí, `127.0.0.1:8090` |

- **`/health`** es el endpoint simple heredado que conservan los tres primeros microservicios. No debe suponerse que esté disponible en los seis.
- **`/health/live`** confirma que la aplicación responde, no demuestra que sus dependencias externas estén operativas.
- **`/health/ready`** es el endpoint usado por los contenedores para comprobar su disponibilidad. En Vehicles, Maintenance, Planning, Notifications y Gateway se realiza una consulta sencilla a PostgreSQL (`SELECT 1`).
- **Statistics** no utiliza base de datos propia: su `/health/ready` devuelve `{"status":"ok","mode":"stateless"}`. Por tanto, su respuesta no acredita que el resto de las API respondan ni que exista una conexión a PostgreSQL.

Los códigos y cuerpos de error pueden variar entre microservicios: **no se garantiza un único HTTP `503`** para cualquier fallo de dependencia. El éxito esperado de un endpoint de salud es HTTP `200`.

## 3. Comprobaciones configuradas en Docker Compose

El archivo [`compose.yaml`](../compose.yaml) incorpora:

| Componente | Comprobación | Notas |
|---|---|---|
| PostgreSQL 17 (`db`) | `pg_isready` | Espera a que la base de datos acepte conexiones |
| Seis microservicios backend | HTTP GET a `127.0.0.1:<puerto>/health/ready` **desde su propio contenedor** | No es necesario exponer Statistics ni Notifications al equipo |
| `frontend` | GET HTTP al puerto 8080 dentro del contenedor Node.js | Desarrollo con `live-server` |
| `frontend-production` | GET HTTP a Nginx por el puerto 80 interno | Puerto 8081 desde Windows |
| `db-init` y cinco servicios `*-migrations` | Ejecución única | Terminan en `Exited (0)`, sin quedar como servicios permanentes |

Las condiciones `service_healthy` y `service_completed_successfully` coordinan la secuencia de inicio: PostgreSQL, creación de bases de datos lógicas, migraciones Alembic, microservicios y frontend. Estas condiciones reducen errores por arranque prematuro, pero **no sustituyen la supervisión operativa de producción**.

La configuración incluye reintentos, intervalos y tiempos iniciales diferentes según el servicio. La política `restart: unless-stopped` se utiliza en los servicios persistentes, pero **Docker no reinicia automáticamente un contenedor únicamente por quedar `unhealthy`**.

## 4. Arranque y verificación desde PowerShell

Primero, con Docker Desktop operativo y un archivo `.env` local configurado a partir de `.env.example`, ejecuta desde la **raíz del repositorio**:

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

El comando de arranque inicia `frontend-production` junto con los servicios de los que depende. No es obligatorio iniciar el frontend de desarrollo. Para arrancarlo también:

```powershell
docker compose up -d --build frontend
```

Puedes observar los estados y el detalle de cada servicio con:

```powershell
docker compose ps
docker compose ps -a
docker compose logs --tail 80 gateway-service
docker compose logs --tail 80 notifications-service
docker compose logs --tail 80 db
```

Los contenedores auxiliares de migración que aparezcan como `Exited (0)` han terminado correctamente, no deben confundirse con un error.

## 5. Comprobaciones HTTP desde Windows

Los servicios publicados en el anfitrión pueden consultarse directamente:

```powershell
Invoke-WebRequest -UseBasicParsing http://localhost:8000/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8001/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8002/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8090/health/ready
Invoke-WebRequest -UseBasicParsing http://localhost:8081/
```

Si has arrancado el frontend de desarrollo, comprueba también:

```powershell
Invoke-WebRequest -UseBasicParsing http://localhost:8080/
```

**No utilices `http://localhost:8003` o `http://localhost:8004` desde Windows:** esos puertos no están publicados al anfitrión en Compose. Para consultar esos servicios, ejecuta la comprobación dentro de sus contenedores con Python (ya incluido en las imágenes):

```powershell
docker compose exec -T statistics-service python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8003/health/ready', timeout=5).read().decode())"
docker compose exec -T notifications-service python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8004/health/ready', timeout=5).read().decode())"
```

Esto comprueba la respuesta HTTP local de cada servicio dentro de la red de contenedores. Una respuesta 200 del frontend significa que Nginx sirve la aplicación, y no demuestra por sí sola la autenticación o el funcionamiento de los formularios.

## 6. Comprobaciones automatizadas y evidencia del Hito 3

El workflow [`MiGaraje CI`](../.github/workflows/ci.yml) inicia un entorno PostgreSQL desechable con `docker compose up -d --build --wait --wait-timeout 300 frontend-production` y ejecuta tres conjuntos de pruebas HTTP: `scripts/integration_tests.py`, `scripts/e2e_gateway.py` y `scripts/e2e_admin.py`. De este modo, CI complementa los *health checks* con operaciones funcionales y permisos reales.

En el **Hito 3**, la memoria [HITO3.md](HITO3.md) recoge capturas de la ejecución temporal en AWS, entre ellas [`compose_healthy.png`](evidencias_hito3/compose_healthy.png) y [`curl_pagina.png`](evidencias_hito3/curl_pagina.png). Tras la demostración se ejecutó `terraform destroy`, por lo que esas capturas son evidencias históricas y **no representan una instancia EC2 que deba seguir encendida**.

## 7. Detener sin borrar datos locales

```powershell
docker compose down
```

Este comando detiene el entorno local y conserva el volumen de PostgreSQL `postgres_data`. **No añadas `-v`** si quieres conservar los datos. La eliminación de volúmenes con `docker compose down -v --remove-orphans` se utiliza en el entorno **desechable** del CI, no en una base de datos local con información que desees conservar.

Para más información: [Docker](docker.md) - [Frontend](frontend.md) - [Pruebas](testing.md) - [Integración continua](ci.md).
