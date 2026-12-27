# Comprobaciones de salud (*health checks*) - MiGaraje

> **Hito 5 - [Issue #41](https://github.com/MercheLorenzo/MiGaraje/issues/41).** Las pruebas siguientes se ejecutan en local. Las referencias al Hito 3 al final de la guía son históricas.

## 1. Qué comprueba cada ruta

Los seis servicios exponen las tres rutas sin credenciales. Las respuestas de salud omiten excepciones, claves, direcciones y datos de usuarios.

| GET | HTTP 200 | Fallo de una dependencia |
|---|---|---|
| `/health/live` | El proceso responde. Ejemplo del Gateway `{"status":"ok","service":"gateway-service"}` | Sigue respondiendo 200 mientras el proceso pueda atender la petición |
| `/health` | `{"status":"ok"}` después de comprobar las dependencias | 503 |
| `/health/ready` | Misma comprobación, con detalles de disponibilidad para Compose y CD | 503 |

## 2. Dependencias y límites

| Servicio | Puerto | Condición de disponibilidad | Acceso local |
|---|---:|---|---|
| Vehicles | 8000 | SELECT 1 en migaraje_vehicles | 127.0.0.1 |
| Maintenance | 8001 | SELECT 1 en migaraje_maintenance | 127.0.0.1 |
| Planning | 8002 | SELECT 1 en migaraje_planning | 127.0.0.1 |
| Statistics | 8003 | Vehicles y Maintenance devuelven 200 y status ok en /health/ready | Red interna |
| Notifications | 8004 | SELECT 1 en migaraje_notifications | Red interna |
| Gateway | 8090 | SELECT 1 en migaraje_gateway | 127.0.0.1 y Nginx en el 8081 |

Las sondas SQL disponen de 1,5 s en total y limitan la sentencia en PostgreSQL a 900 ms. Abren una conexión asíncrona de corta duración con la configuración del servicio. Esto comprueba la conectividad y la ejecución de SQL, sin medir la saturación del pool de negocio. Las pruebas locales con SQLite reutilizan el motor del servicio. Statistics consulta sus dos fuentes en paralelo con un presupuesto conjunto de 2 s. Ambos límites dejan margen frente a los 3 s de la petición de Compose.

Una respuesta correcta de Gateway comprueba su base de datos. Cada API verifica sus propias dependencias. Así se evitan ciclos y se mantienen independientes las sondas de proceso. Los flujos de negocio se comprueban con las [pruebas funcionales](testing.md).

Ejemplos de disponibilidad de Gateway y Statistics, seguidos de dos fallos controlados con HTTP 503.

```json
{"status":"ok","database":"ok"}
{"status":"ok","mode":"stateless","dependencies":"ok"}
{"detail":{"status":"error","service":"vehicles-service","database":"unavailable"}}
{"detail":{"status":"error","service":"statistics-service","dependencies":"unavailable"}}
```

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

Nginx reenvía las tres rutas al Gateway. La primera llamada debe devolver JSON con el estado, incluso si se accede desde el puerto del frontend.

```powershell
curl.exe -i http://127.0.0.1:8081/health
curl.exe -i http://127.0.0.1:8081/health/live
curl.exe -i http://127.0.0.1:8081/health/ready
```

También se pueden consultar los servicios publicados en el anfitrión.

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

## 6. Comprobaciones automatizadas

[El contrato de salud](../tests/observability/test_health.py) se ejecuta en cada servicio desde la matriz de CI. Simula indisponibilidad, una demora superior al límite y recuperación. Comprueba que Statistics rechaza una fuente con HTTP 503, JSON inválido o estado incorrecto. No requiere parar PostgreSQL ni modificar AWS.

Ejemplo desde la raíz con un entorno virtual activo. Repite el bloque dentro de cada servicio o usa la matriz de CI.

```powershell
Push-Location services/vehicles-service
python -m pip install -r requirements-dev.txt
python -m pytest -q tests ../../tests/observability
Pop-Location
```

Cada imagen usa su directorio como contexto de construcción. Las cinco copias de `app/core/db_health.py` deben permanecer idénticas. El contrato comprueba esta condición.


El workflow [`MiGaraje CI`](../.github/workflows/ci.yml) inicia un entorno PostgreSQL desechable con `docker compose up -d --build --wait --wait-timeout 300 frontend-production` y ejecuta tres conjuntos de pruebas HTTP: `scripts/integration_tests.py`, `scripts/e2e_gateway.py` y `scripts/e2e_admin.py`. De este modo, CI complementa los *health checks* con operaciones funcionales y permisos reales.

En el **Hito 3**, la memoria [HITO3.md](HITO3.md) recoge capturas de la ejecución temporal en AWS, entre ellas [`compose_healthy.png`](evidencias_hito3/compose_healthy.png) y [`curl_pagina.png`](evidencias_hito3/curl_pagina.png). Tras la demostración se ejecutó `terraform destroy`, por lo que esas capturas son evidencias históricas y **no representan una instancia EC2 que deba seguir encendida**.

### Comprobación después de la carga en AWS

La [captura posterior a k6](evidencias_hito5/aws/bd899b29/capturas/aws28_saludTrasCarga.png) permite comprobar la revisión, el estado del Gateway y la conectividad con su base. Los [detalles por fase](evidencias_hito5/aws/bd899b29/README.md#recursos-de-la-instancia) complementan ese instante con 57 muestras del estado de los ocho contenedores.

## 7. Detener sin borrar datos locales

```powershell
docker compose down
```

Este comando detiene el entorno local y conserva el volumen de PostgreSQL `postgres_data`. **No añadas `-v`** si quieres conservar los datos. La eliminación de volúmenes con `docker compose down -v --remove-orphans` se utiliza en el entorno **desechable** del CI, no en una base de datos local con información que desees conservar.

Para más información: [Docker](docker.md) - [Frontend](frontend.md) - [Pruebas](testing.md) - [Integración continua](ci.md).
