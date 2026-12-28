# MiGaraje - Hito 5 - Salud, logs JSON y pruebas de carga con k6

En la prueba local del **26 de diciembre de 2026**, MiGaraje atendió **748 lecturas autenticadas sin fallos ni respuestas 5xx**. Al pasar de uno a seis usuarios virtuales, el rendimiento subió de 3,33 a 17,60 peticiones por segundo y el p95 de latencia pasó de 129 a 214 ms.

[Revisión del ensayo local `add1657`](https://github.com/MercheLorenzo/MiGaraje/commit/add1657ec1149eec892807bab4b5d9575bc97be7) - [GitHub Actions #102](https://github.com/MercheLorenzo/MiGaraje/actions/runs/51940196499) - [CI de esa revisión](https://github.com/MercheLorenzo/MiGaraje/blob/add1657ec1149eec892807bab4b5d9575bc97be7/.github/workflows/ci.yml)

Esta página conserva los resultados locales. El [ensayo público de AWS](evidencias_hito5/aws/bd899b29/README.md) se ejecutó el 27 de diciembre sobre `e04d410`, con otras duraciones y muestreo de recursos. La [guía de AWS](HITO5_AWS.md) explica cómo verificar una nueva instancia.

## Preparación local

Ejecuta los bloques en PowerShell desde la raíz del repositorio. Usa Python 3.11 o posterior, `curl.exe`, Docker Desktop con contenedores Linux y Compose compatible con `--wait` y el [archivo de configuración local](../.env.example). Si ya tienes un `.env` configurado, consérvalo. Para una instalación nueva, sigue el [README principal](../README.md).

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

Deben aparecer ocho contenedores `healthy` entre PostgreSQL, Nginx y las seis API. La inicialización de bases de datos y las cinco migraciones terminan con `Exited (0)`.

## 1. Salud de los seis microservicios - [#41](https://github.com/MercheLorenzo/MiGaraje/issues/41)

La **sonda de vida** indica si el proceso responde. La **sonda de disponibilidad** comprueba además si puede acceder a sus dependencias. Así, una caída de PostgreSQL se distingue de una caída de la propia API.

| Ruta GET | Operación normal | Dependencia caída o demasiado lenta | Tras recuperar la dependencia |
|---|---:|---:|---:|
| `/health/live` | 200 | 200 | 200 |
| `/health` | 200 | 503 | 200 |
| `/health/ready` | 200 | 503 | 200 |

Gateway, Vehicles, Maintenance, Planning y Notifications ejecutan [`SELECT 1`](../services/gateway-service/app/core/db_health.py) en su propia base de datos con un límite total de 1,5 s. [Statistics](../services/statistics-service/app/core/upstream_health.py) consulta en paralelo la disponibilidad de Vehicles y Maintenance con un límite conjunto de 2 s. Las cinco API con base de datos usan `pool_pre_ping=True` para detectar conexiones caducadas antes de reutilizarlas. En una prueba local aislada, tras reiniciar PostgreSQL, la primera lectura de vehículos, mantenimientos y reglas devolvió HTTP 200 en los tres casos.

Comprueba las tres rutas del Gateway a través de Nginx. La última debe devolver `{"status":"ok","database":"ok"}`. Esta respuesta describe la base de datos del Gateway. Compose consulta por separado la disponibilidad de cada API.

```powershell
curl.exe -i http://127.0.0.1:8081/health/live
curl.exe -i http://127.0.0.1:8081/health
curl.exe -i http://127.0.0.1:8081/health/ready
```

La [guía de salud](health-checks.md) incluye las consultas internas de Statistics y Notifications. Las [pruebas de dependencia y recuperación](../tests/observability/test_health.py) simulan demora y fallo sin detener la base de datos local.

## 2. Seguimiento de una petición - [#42](https://github.com/MercheLorenzo/MiGaraje/issues/42)

Las seis API escriben un objeto JSON por línea en `stdout`. El [middleware](../services/gateway-service/app/core/telemetry.py) acepta un único UUID v4 en `X-Request-ID`, genera otro si hace falta y lo devuelve al cliente. El [cliente HTTP del Gateway](../services/gateway-service/app/clients/services_client.py) propaga el identificador a la API de destino.

Cada evento HTTP incluye fecha UTC, nivel, servicio, evento, identificador, método, plantilla de ruta, estado y duración en milisegundos. La selección de campos excluye cuerpos, parámetros, cookies, tokens, matrículas y mensajes de excepción. Uvicorn tiene desactivado su registro de acceso para evitar duplicados.

Entra en [MiGaraje local](http://127.0.0.1:8081/) con una cuenta de prueba y abre **Mis vehículos**. También puedes ejecutar este bloque justo después de la carga del apartado 3.

```powershell
$eventos = docker compose logs --no-log-prefix --no-color --since 10m gateway-service vehicles-service |
    Where-Object { $_ -match '^\s*\{' } |
    ForEach-Object { $_ | ConvertFrom-Json }

$peticion = $eventos | Where-Object {
    $_.service -eq 'gateway-service' -and $_.route -eq '/api/vehicles' -and
    $_.method -eq 'GET' -and $_.status -eq 200
} | Select-Object -Last 1

if (-not $peticion.request_id) { throw 'Abre Mis vehículos con sesión iniciada y repite el bloque.' }
$eventos | Where-Object { $_.request_id -eq $peticion.request_id } |
    Format-Table service, route, status, request_id -AutoSize
```

En la ejecución local, las dos líneas corresponden a **una misma petición**. El UUID cambiará al repetirla.

| Servicio | Ruta | HTTP | `request_id` |
|---|---|---:|---|
| `gateway-service` | `/api/vehicles` | 200 | `f19a174e-cae7-4778-94b0-705870c2a3bc` |
| `vehicles-service` | `/vehicles` | 200 | `f19a174e-cae7-4778-94b0-705870c2a3bc` |

Para observar un rechazo, ejecuta `curl.exe -i http://127.0.0.1:8081/api/vehicles` sin credenciales. El Gateway debe responder **401**. La [guía de logs](logs-json.md) muestra los eventos completos. CI comprueba [el formato y la exclusión de datos sensibles](../tests/observability/test_json.py) y [la propagación del identificador](../services/gateway-service/tests/test_trace.py).

## 3. Carga concurrente con Grafana k6 - [#43](https://github.com/MercheLorenzo/MiGaraje/issues/43)

Utiliza una cuenta sintética de rol `user` con al menos un vehículo. El [lanzador local](../tests/load/local.py) pide las credenciales de forma interactiva y utiliza la imagen `grafana/k6:2.4.0`. Ejecuta primero una comprobación breve (*smoke*) y, si pasa, las cuatro fases de la suite.

```powershell
python -X utf8 tests/load/local.py --docker --suite
if ($LASTEXITCODE -ne 0) { throw 'Revisa la cuenta, los datos y los umbrales de k6.' }
```

El [script del ensayo local](https://github.com/MercheLorenzo/MiGaraje/blob/add1657ec1149eec892807bab4b5d9575bc97be7/tests/load/migaraje.js) inicia sesión una vez por perfil y excluye el login de las métricas. Los usuarios virtuales (VU) comparten la cuenta y consultan `GET /api/vehicles` y `GET /api/statistics/summary`. Cada lectura exige HTTP 200 y un JSON con la estructura esperada. La pausa entre iteraciones es de 500 ms y el límite por petición es de 4 s. El [script actual](../tests/load/migaraje.js) añade marcas de tiempo y un identificador de ensayo para correlacionar las fases en AWS.

### Resultados locales del 26/12/2026

**Evidencias de esta ejecución:** [Captura de k6 y del Request ID compartido](evidencias_hito5/testHito5.png) - [Smoke de 16 lecturas](evidencias_hito5/smoke-20261226T111553169897Z.json) - [Suite de 732 lecturas](evidencias_hito5/suite-20261226T111728904931Z.json)

| Fase | VU | Duración | Lecturas | RPS | p95 (ms) | p99 (ms) | Fallos | HTTP 5xx |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Smoke | 1 | 5 s | 16 | 3,200 | 152,565 | 155,520 | 0 % | 0 % |
| Referencia | 1 | 15 s | 50 | 3,333 | 128,829 | 138,644 | 0 % | 0 % |
| Carga sostenida | 3 | 30 s | 282 | 9,400 | 161,302 | 203,244 | 0 % | 0 % |
| Estrés | 6 | 20 s | 352 | 17,600 | 214,411 | 332,191 | 0 % | 0 % |
| Recuperación | 1 | 15 s | 48 | 3,200 | 150,259 | 184,747 | 0 % | 0 % |

La suite sumó **732 lecturas** y el smoke añadió **16**. El proceso terminó con código `0`. Los RPS se calculan dividiendo las lecturas entre los segundos programados de cada fase. En estrés, el 95 % de las lecturas tardó unos 214 ms o menos y el 99 % quedó por debajo de unos 332 ms.

Al volver a un usuario, el rendimiento se acercó al inicial. El p95 bajó a 150 ms y quedó un 16,6 % por encima de la referencia. Con solo 48 lecturas de recuperación, el p99 es orientativo. El [ensayo posterior en AWS](evidencias_hito5/aws/bd899b29/README.md) incorporó muestras de CPU, memoria y salud sin llegar al criterio de saturación en el intervalo probado.

Consulta el último resumen local para distinguir fallos generales, respuestas 5xx, errores 4xx y tiempos de espera agotados.

```powershell
$ultimo = Get-ChildItem tests/load/results/suite-*.json |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $ultimo) { throw "No hay una suite local guardada. Comprueba el resultado del smoke." }
$informe = Get-Content $ultimo.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
$informe | Select-Object aborted, thresholds_ok
$informe.phases | Format-Table phase, window_complete, failure_pct, http_5xx_pct, http_4xx, timeouts, invalid_body -AutoSize
```

Una ejecución completa que supera los umbrales debe mostrar `aborted = False`, `thresholds_ok = True` y `window_complete = True` en cada fase. Los informes de `tests/load/results/` quedan fuera de Git. El [JSON de ejemplo](../tests/load/ejemplo-local.json) procede de otra ejecución. La [guía de k6](../tests/load/README.md) explica los parámetros, los criterios de parada y la configuración para HTTPS.

## Alcance de la validación

GitHub Actions ejecutó las pruebas de las seis API, los contratos de observabilidad y la integración HTTP con PostgreSQL. Las mediciones de k6 de esta página proceden de una ejecución local con Docker. El [despliegue público por HTTPS](https://github.com/MercheLorenzo/MiGaraje/issues/44) y el [análisis de carga y recursos en AWS](https://github.com/MercheLorenzo/MiGaraje/issues/45) se documentan en el [registro de despliegue](evidencias_hito5/aws/bd899b29/DESPLIEGUE.md) y en la [comparación de entornos](evidencias_hito5/README.md).

Al terminar, `docker compose down` detiene el entorno local y conserva el volumen de PostgreSQL.
