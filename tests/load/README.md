# MiGaraje - Pruebas de carga con k6

[Issue #43](https://github.com/MercheLorenzo/MiGaraje/issues/43) - Hito 5. Versión probada de Grafana k6 **2.4.0**. El script [migaraje.js](migaraje.js) mide la API con lecturas autenticadas y no crea ni modifica datos. El lanzador [local.py](local.py) necesita Python 3.11 o superior y la biblioteca estándar.

## Preparar el escenario local

Usa una instalación de desarrollo con datos ficticios. Desde la raíz, con Docker Desktop en modo Linux y el `.env` local configurado, ejecuta en PowerShell lo siguiente.

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
curl.exe -fsS http://127.0.0.1:8081/health
```

En [MiGaraje local](http://127.0.0.1:8081/) crea o reutiliza un usuario de prueba de rol `user` con al menos un vehículo. Ejemplo reproducible con una cuenta independiente y datos inventados.

- Crea un Toyota Corolla de 2022 con 45.000 km y sin matrícula.
- Registra un cambio de aceite de 90 € para comparar el historial con el resumen. El coste es un ejemplo y no está fijado en el script.
- Comprueba que ves el vehículo en la web. El despliegue de AWS puede tener una base de datos diferente.

## Ejecutar en Windows

Con Docker Desktop basta la segunda línea si ya conoces la versión. La imagen de k6 se descarga la primera vez. El contenedor temporal comparte la red del frontend de Compose y consulta Nginx en su puerto interno 80.

```powershell
docker run --rm grafana/k6:2.4.0 version
python -X utf8 tests/load/local.py --docker --suite
```

El lanzador pide el correo y la contraseña de prueba. La contraseña queda oculta. Primero ejecuta un smoke de 5 s. Solo continúa si pasa. Para ejecutar el smoke por separado, omite `--suite`. Con k6 nativo instalado, omite `--docker` y se usará el puerto publicado 8081. Los perfiles del lanzador son fijos y solo apuntan al entorno local.

Consulta los resúmenes guardados fuera del control de versiones.

```powershell
Get-ChildItem tests/load/results/*.json
$ultimo = Get-ChildItem tests/load/results/suite-*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1
(Get-Content $ultimo.FullName -Raw -Encoding UTF8 | ConvertFrom-Json).phases | Format-Table
```

## Perfil de tráfico

Se inicia sesión una vez en `setup()` y se exige un usuario sin privilegios. Los usuarios virtuales (VU) comparten el token de esa cuenta sintética. Se miden lectores concurrentes de un mismo conjunto de datos. Cada iteración consulta, en orden, `GET /api/vehicles` y `GET /api/statistics/summary` y después espera. La última iteración puede quedar parcial al cerrar la ventana. Se comprueba HTTP 200 y la estructura de ambos JSON, incluidos los vehículos y los contadores del resumen.

| Fase | VU | Tiempo | Objetivo |
|---|---:|---:|---|
| smoke | 1 | 5 s | Detectar fallos de acceso y contenido |
| baseline | 1 | 15 s | Obtener una referencia |
| load | 3 | 30 s | Mantener lecturas concurrentes |
| stress | 6 | 20 s | Aumentar la demanda dentro de límites |
| recovery | 1 | 15 s | Repetir la referencia y comparar |

Cada fase usa `constant-vus`. Entre las ventanas de la suite se reservan el timeout más un segundo para cerrar solicitudes sin solapar fases. La suite predeterminada dura aproximadamente 95 s, más el inicio de sesión. El perfil pequeño sirve para validar el procedimiento. En el [ensayo en AWS](../../docs/evidencias_hito5/aws/bd899b29/README.md) se analizaron los recursos y la recuperación sin alcanzar el criterio de saturación.

## Métricas y criterios de parada

Los contadores propios excluyen el login. No uses las métricas globales de k6 para comparar fases.

- `requests` cuenta las lecturas medidas, también las fallidas. `rps` divide las peticiones de la fase por sus segundos programados. Las ventanas incompletas muestran RPS nulo.
- `p95_ms` y `p99_ms` son los percentiles de `response.timings.duration` de las dos rutas, sin pausas. Los percentiles de muestras pequeñas son orientativos.
- `failures` cuenta una vez cada petición con estado distinto de 200 o cuerpo inválido. `failure_pct` usa como denominador todas las lecturas de la fase. `http_5xx_pct` usa el mismo denominador y solo cuenta respuestas 500–599.
- También se registran `http_4xx`, `timeouts` (códigos k6 1050 y 1211) e `invalid_body`. Un fallo de transporte puede sumar un fallo general sin recibir código HTTP.
- Se rechazan credenciales incorrectas y cuentas administradoras. Se interrumpe al observar 401/403 durante la carga o tres fallos consecutivos del mismo VU. El umbral agregado del 10 % permite abortar tras 5 s cuando k6 lo evalúa. El smoke exige cero fallos. Cada fase requiere al menos una petición y cero cuerpos 200 inválidos.
- Si se alcanza un límite de gasto, se pierde el control del entorno o la salud empeora de forma sostenida, pulsa Ctrl+C. Conserva el motivo, el código de salida y solo los resultados completos. Revisa `aborted`, `window_complete` y `thresholds_ok`. Las interrupciones forzadas pueden impedir la exportación.

## Configuración directa con k6 nativo

El JS permite variar los parámetros sin editarlo. Ejemplo local para una cuenta ficticia. Usa una sesión de PowerShell nueva para evitar que otras variables de k6 cambien la prueba.

```powershell
k6 version
$cuenta = Get-Credential -Message "Cuenta de prueba de MiGaraje"
$env:BASE_URL = "http://127.0.0.1:8081"
$env:MG_PROFILE = "suite"
$env:MG_LOAD_VUS = "3"
$env:MG_STRESS_VUS = "6"
$env:MG_EXPORT = "1"
try {
    $env:MG_EMAIL = $cuenta.UserName
    $env:MG_PASSWORD = $cuenta.GetNetworkCredential().Password
    k6 run --quiet --no-usage-report tests/load/migaraje.js
    if ($LASTEXITCODE -ne 0) { throw "Revisa la prueba antes de continuar" }
} finally {
    Remove-Item Env:MG_EMAIL, Env:MG_PASSWORD, Env:MG_CONFIRM_PUBLIC -ErrorAction SilentlyContinue
    Remove-Item Env:BASE_URL, Env:MG_PROFILE, Env:MG_LOAD_VUS, Env:MG_STRESS_VUS, Env:MG_EXPORT -ErrorAction SilentlyContinue
    Remove-Variable cuenta
}
```

| Variable | Predeterminado | Valores admitidos |
|---|---:|---|
| MG_PROFILE | smoke | smoke o suite |
| MG_SMOKE_S | 5 | 3–30 |
| MG_BASE_VUS | 1 | 1–10, igual en recuperación |
| MG_LOAD_VUS | 3 | 2–25 |
| MG_STRESS_VUS | 6 | 3–50 |
| MG_BASE_S | 15 | 3–300, igual en recuperación |
| MG_LOAD_S | 30 | 3–300 |
| MG_STRESS_S | 20 | 3–180 |
| MG_PAUSE_MS | 500 | 100–5000 |
| MG_TIMEOUT_S | 4 | 1–15 |
| MG_EXPORT | desactivado | 1 crea h5-PERFIL-INSTANTE.json en el directorio actual |

Los valores de VU deben crecer estrictamente entre referencia, carga y estrés. Los límites son decisiones de esta práctica. Los valores máximos no son objetivos de capacidad. El JSON exportado se construye con campos permitidos y excluye credenciales, URL y respuestas. Evita la depuración HTTP, el volcado completo del resumen y cualquier publicación de variables de entorno. Usa solo credenciales de prueba y revisa el JSON antes de compartirlo.

## Ejecución pública por HTTPS

Para reproducir el ensayo de diciembre, sigue la [guía de AWS](../../docs/HITO5_AWS.md) y ejecuta el lanzador `scripts/hito5.py load` desde un equipo externo. Configura 12, 30, 45, 30 y 30 segundos y vincula los registros de EC2 con las cinco fases. El [informe de resultados](../../docs/evidencias_hito5/aws/bd899b29/README.md) conserva la evidencia. La URL del ensayo está retirada.

### Uso directo de k6 con otro despliegue propio

Las opciones siguientes cambian el destino del cliente. El muestreo remoto de la guía de AWS requiere su lanzador específico.

Solo para el despliegue propio autorizado y con presupuesto controlado. Primero comprueba que la URL pública funciona sin túnel y que existe un conjunto sintético. Desde un equipo externo al servidor, sustituye la configuración de destino y perfil del ejemplo anterior por las siguientes líneas. Conserva la lectura segura de credenciales, el comando de k6 y la limpieza del bloque `finally`.

```powershell
$env:BASE_URL = (Read-Host "Origen HTTPS de tu MiGaraje, sin ruta").TrimEnd('/')
$env:MG_CONFIRM_PUBLIC = $env:BASE_URL
$env:MG_PROFILE = "smoke"
```

Tras verificar el smoke, repite el bloque completo con `MG_PROFILE` en `suite`. Registra SHA, horarios UTC, tamaño de instancia, muestra, CPU, memoria y salud en cada fase. No se siguen redirecciones. Guarda los resultados revisados por separado de la [muestra local](ejemplo-local.json).

## Interpretar la muestra incluida

El archivo de ejemplo procede de una ejecución local con k6 nativo, Nginx 1.26.3, seis procesos Uvicorn y PostgreSQL 17.12 con las cinco migraciones de MiGaraje. Se utilizó un usuario sintético con un Toyota Corolla, un mantenimiento de 90 € y los parámetros predeterminados. El cliente y la aplicación compartían recursos. Los resultados sirven para comprobar el script, sin estimar la capacidad de EC2.

| Fase | Peticiones | RPS | p95 (ms) | p99 (ms) | Fallos | 5xx |
|---|---:|---:|---:|---:|---:|---:|
| Referencia | 58 | 3,867 | 19,210 | 26,349 | 0 | 0 |
| Carga | 338 | 11,267 | 29,335 | 35,926 | 0 | 0 |
| Estrés | 451 | 22,550 | 39,085 | 59,555 | 0 | 0 |
| Recuperación | 56 | 3,733 | 35,573 | 45,473 | 0 | 0 |

Las 903 lecturas completaron sin fallos. El rendimiento creció con los usuarios concurrentes. Durante la recuperación los RPS se acercaron al valor de referencia, aunque el p95 siguió por encima. Esta ejecución breve no permite afirmar una recuperación completa de la latencia ni localizar el límite de saturación.
