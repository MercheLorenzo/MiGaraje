# Logs JSON y seguimiento de peticiones

Hito 5 - [Issue #42](https://github.com/MercheLorenzo/MiGaraje/issues/42). Los seis procesos FastAPI emiten un objeto JSON en cada línea de salida estándar. El alcance es la aplicación y su servidor Uvicorn. PostgreSQL, Nginx y las migraciones tienen registros propios.

## Qué se puede leer

Cada registro contiene hora UTC, nivel, servicio, evento e identificador. Los eventos HTTP incluyen método, plantilla de ruta, estado y milisegundos desde la entrada en el middleware hasta que termina la aplicación ASGI. Los eventos de proceso sin petición tienen `request_id` nulo. Se desactiva el registro de acceso predeterminado de Uvicorn para evitar duplicados. Un fallo sin controlar puede generar también un evento de servidor.

Ejemplo de una misma petición observada en dos servicios y de una consulta sin sesión. Las duraciones son ilustrativas.

```json
{"timestamp":"2026-12-22T18:00:00.010+00:00","level":"INFO","service":"vehicles-service","event":"http.request","request_id":"a3561d2e-ef00-427e-b7f2-89532dcb3f63","method":"GET","route":"/vehicles","status":200,"duration_ms":3.1}
{"timestamp":"2026-12-22T18:00:00.014+00:00","level":"INFO","service":"gateway-service","event":"http.request","request_id":"a3561d2e-ef00-427e-b7f2-89532dcb3f63","method":"GET","route":"/api/vehicles","status":200,"duration_ms":9.2}
{"timestamp":"2026-12-22T18:00:04.010+00:00","level":"INFO","service":"gateway-service","event":"http.request","request_id":"f254a0cd-d337-4bfc-a0e5-e46121ea3553","method":"GET","route":"/api/vehicles","status":401,"duration_ms":1.4}
```

El middleware acepta un único UUID v4 con guiones en `X-Request-ID`. Si falta o su formato es incorrecto, genera otro. El ID se devuelve al cliente y se propaga a los clientes HTTP internos con un `ContextVar` que se limpia al finalizar. Correlaciona eventos y carece de valor como credencial.

El formateador selecciona los campos permitidos. Descarta los mensajes libres, parámetros, cuerpos, URLs originales, tokens, cookies y trazas de excepción. Por ejemplo, se registra `/api/vehicles/{vehicle_id}`. Las rutas desconocidas aparecen como `<unmatched>`. Esto limita el detalle de diagnóstico disponible en producción.

## Comprobar desde PowerShell

Arranca [Compose](health-checks.md) y ejecuta lo siguiente.

```powershell
curl.exe -i http://127.0.0.1:8081/api/vehicles
docker compose logs --no-log-prefix --no-color --tail 8 gateway-service
```

La petición anónima devuelve 401. Para comprobar un acceso correcto, entra en la web con una cuenta de prueba, abre «Mis vehículos» y localiza el GET a `/api/vehicles` en la pestaña Red del navegador. Copia únicamente la cabecera **de respuesta** `X-Request-ID`. En PowerShell ejecuta lo siguiente.

```powershell
$rid = Read-Host "UUID de la respuesta"
docker compose logs --no-log-prefix --no-color --since 5m gateway-service vehicles-service |
    Select-String -SimpleMatch $rid
```

Deben aparecer dos eventos con el mismo identificador y servicios diferentes. En una EC2 activa se consultan desde una sesión de Systems Manager con `sudo docker ps --format '{{.Names}}'` y `sudo docker logs --tail 30 NOMBRE_DEL_CONTENEDOR` para el color activo. El [ejemplo de consola](evidencias_hito5/aws/bd899b29/capturas/aws26_logsJSON.png) contiene dos peticiones distintas del mismo ensayo. Para demostrar la propagación entre servicios, consulta el [par de eventos de estrés](evidencias_hito5/aws/bd899b29/README.md#registros-y-capturas), con el UUID completo compartido.

## Verificación automática

La matriz de CI ejecuta [el contrato JSON](../tests/observability/test_json.py) para las seis API y [la prueba del cliente de Vehicles](../services/gateway-service/tests/test_trace.py) para Gateway. Comprueba el formato, la correlación, el rechazo de IDs inválidos, los errores y la ausencia de marcadores sensibles. Los contextos de Docker son independientes y cada uno incluye el mismo archivo `app/core/telemetry.py`. Una prueba detecta divergencias entre copias.
