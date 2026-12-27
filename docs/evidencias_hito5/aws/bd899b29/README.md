# MiGaraje en AWS · Rendimiento y recuperación

El 27 de diciembre de 2026, MiGaraje completó **952 lecturas autenticadas sin fallos** en cinco fases. Con seis usuarios virtuales procesó 14,467 lecturas por segundo. El p99 llegó a 482,165 ms, más del doble del valor observado con tres usuarios. Al volver a un solo usuario, el rendimiento y el p95 cumplieron el criterio de recuperación.

![Lecturas por segundo y latencias p95 y p99 de las cinco fases del ensayo](rendimiento.png)

[Despliegue y retirada](DESPLIEGUE.md) · [Salida de k6 y código de retorno](capturas/aws27_resultadosK6.png) · [Índice de evidencias](../../README.md)

## Condiciones del ensayo

| Dato | Valor |
|---|---|
| Ensayo | `bd899b29` · [Contexto y comprobaciones HTTPS](contexto.json) |
| Fecha y hora | 27/12/2026, 17:26:36–17:29:34 UTC. Esta franja corresponde a la medición. |
| Versión medida | [e04d410c0a05562efceb7c740c23772ed49c0b75](https://github.com/MercheLorenzo/MiGaraje/commit/e04d410c0a05562efceb7c740c23772ed49c0b75) · entorno `blue` |
| GitHub Actions | [CI 52137828790](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52137828790) · [CD 52138213065, intento 1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52138213065/attempts/1) |
| Servidor | Una EC2 `m7i-flex.large` en `eu-north-1a`, con ocho contenedores |
| Cliente | PC externo en Granada, España · Docker · `grafana/k6:2.4.0` |
| Acceso | HTTPS a la IPv4 pública de la instancia. La dirección que figura en el contexto es histórica y puede reasignarse. |
| Datos | Una cuenta de prueba compartida por los usuarios virtuales, un Toyota Corolla de 2022 con 45.000 km y un cambio de aceite de 90 € |
| Operaciones | GET `/api/vehicles` y GET `/api/statistics/summary`. Pausa de 500 ms tras cada iteración y 4 s de espera máxima por petición. |

El [lanzador de AWS](https://github.com/MercheLorenzo/MiGaraje/blob/e04d410c0a05562efceb7c740c23772ed49c0b75/scripts/hito5.py) ejecutó primero [smoke](smoke.json) y después la [suite](suite.json). Ambos perfiles completaron sus ventanas y superaron sus umbrales. No se abortó ningún perfil (`aborted=false`, `thresholds_ok=true` en ambos resúmenes). El cliente devolvió código 0. Se reservaron 15 minutos de margen al inicio. La ejecución completa duró 2 min 58 s, con 147 segundos de carga programada.

El [script de k6](https://github.com/MercheLorenzo/MiGaraje/blob/e04d410c0a05562efceb7c740c23772ed49c0b75/tests/load/migaraje.js) interrumpe el ensayo ante autenticación inválida, HTTP 401 o 403, o tres fallos consecutivos de un usuario virtual. A partir de 5 s evalúa si la tasa agregada de fallos alcanza el 10 %. La prueba inicial exige cero fallos. Cada fase requiere lecturas y cero respuestas 200 con contenido inválido. El procedimiento prevé detener la prueba si se agota el presupuesto o se degrada la salud.

## Lecturas externas

Cada enlace de fase abre el JSON con sus métricas de k6, intervalos del cliente y del Gateway, eventos de ejemplo y muestras de recursos. VU indica el número de usuarios virtuales concurrentes.

| Fase | VU | Segundos | Lecturas | RPS | p95 (ms) | p99 (ms) | Fallos (%) | 5xx (%) | 4xx | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [smoke](smoke-detalle.json) | 1 | 12 | 30 | 2,500 | 287,157 | 316,988 | 0 (0 %) | 0 (0 %) | 0 | 0 |
| [baseline](baseline-detalle.json) | 1 | 30 | 76 | 2,533 | 176,010 | 186,020 | 0 (0 %) | 0 (0 %) | 0 | 0 |
| [load](load-detalle.json) | 3 | 45 | 336 | 7,467 | 188,650 | 224,978 | 0 (0 %) | 0 (0 %) | 0 | 0 |
| [stress](stress-detalle.json) | 6 | 30 | 434 | 14,467 | 233,848 | 482,165 | 0 (0 %) | 0 (0 %) | 0 | 0 |
| [recovery](recovery-detalle.json) | 1 | 30 | 76 | 2,533 | 184,484 | 222,267 | 0 (0 %) | 0 (0 %) | 0 | 0 |

Los RPS se calculan dividiendo las lecturas entre los segundos programados de cada fase. Los percentiles de duración HTTP agrupan las dos rutas. La autenticación inicial queda fuera de las lecturas. El p95 y el p99 son los percentiles informados por k6.

Un fallo puede ser un estado distinto de 200, un error de transporte o un 200 con contenido inválido. La tasa de fallos y la tasa 5xx usan como denominador las lecturas de la fase. Las categorías pueden solaparse. Se observaron **0 fallos, 0 respuestas 5xx, 0 respuestas 4xx, 0 timeouts y 0 cuerpos inválidos**. Los 401 de las comprobaciones sin sesión son resultados esperados fuera del ensayo.

## Recursos de la instancia

| Fase | Intervalo del Gateway (UTC) | GET | Muestras | CPU media (%) | CPU máx. (%) | RAM máx. (%) | Contenedores (MiB máx.) | Muestras con fallo de salud |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [smoke](smoke-detalle.json) | 17:26:46.214 – 17:26:57.933 | 30 | 4 | 10,48 | 22,68 | 15,91 | 511,4 | 0 |
| [baseline](baseline-detalle.json) | 17:27:01.874 – 17:27:31.246 | 76 | 11 | 22,66 | 47,03 | 16,23 | 530,2 | 0 |
| [load](load-detalle.json) | 17:27:36.895 – 17:28:21.576 | 336 | 18 | 20,75 | 41,10 | 16,44 | 557,4 | 0 |
| [stress](stress-detalle.json) | 17:28:26.702 – 17:28:56.637 | 434 | 12 | 32,62 | 60,36 | 16,93 | 596,1 | 0 |
| [recovery](recovery-detalle.json) | 17:29:01.714 – 17:29:31.407 | 76 | 12 | 16,68 | 45,08 | 17,01 | 596,2 | 0 |

Los recuentos del Gateway y k6 coinciden en cada fase. Las 57 muestras contienen el estado de los ocho contenedores. Las 456 observaciones de salud fueron `healthy`. El muestreo es periódico y puede dejar fuera picos breves.

El [muestreador en EC2](https://github.com/MercheLorenzo/MiGaraje/blob/e04d410c0a05562efceb7c740c23772ed49c0b75/deploy/hito5_host.py) calcula la CPU del servidor mediante diferencias de `/proc/stat` y estima la RAM usada a partir de `MemAvailable`. La memoria conjunta de los contenedores es el máximo de la suma por muestra. Su alcance difiere de la RAM total de la máquina. El [generador del informe](https://github.com/MercheLorenzo/MiGaraje/blob/e04d410c0a05562efceb7c740c23772ed49c0b75/scripts/h5_report.py) selecciona cada muestra según la ventana UTC del Gateway.

### Consumo por contenedor en estrés

| Contenedor | CPU media (%) | CPU máx. (%) | Memoria máx. (MiB) |
|---|---:|---:|---:|
| gateway-service | 19,81 | 43,38 | 135,3 |
| statistics-service | 14,65 | 37,69 | 84,1 |
| vehicles-service | 7,31 | 31,20 | 74,0 |
| maintenance-service | 4,78 | 33,27 | 67,7 |
| notifications-service | 3,94 | 23,67 | 66,7 |
| maintenance-planning-service | 2,39 | 27,56 | 65,2 |
| db | 1,78 | 3,67 | 103,2 |
| frontend-production | 0,37 | 0,48 | 4,1 |

Las cifras de CPU de los contenedores proceden de `docker stats`. Cada contenedor puede utilizar más de un núcleo. Sus porcentajes se interpretan por separado de la CPU global del servidor. Los máximos de cada contenedor pueden producirse en momentos distintos.

## Interpretación

Al pasar de 3 a 6 usuarios virtuales, las lecturas por segundo subieron de 7,467 a 14,467 (aproximadamente un 94 %). El p95 aumentó un 24,0 % y el p99 pasó de 224,978 a 482,165 ms (+114,3 %). Las peticiones más lentas acusaron el aumento de concurrencia aunque todas las lecturas terminaron correctamente.

El criterio de saturación requería un aumento de RPS inferior al 10 % junto con un incremento del p95 de al menos el 50 % o una mayor tasa de fallos. La prueba no alcanzó ese umbral. El máximo observado fue de 14,467 RPS en una EC2. El despliegue blue-green cambia la versión que recibe tráfico en esa instancia. Durante el ensayo el número de servidores permaneció fijo, sin autoescalado.

Con un usuario virtual, la recuperación volvió a 2,533 RPS y el p95 pasó de 176,010 a 184,484 ms (+4,8 % respecto a la referencia). Se cumplió el criterio de recuperación de ±15 % en RPS, un incremento máximo del 20 % en p95, sin aumento de fallos y con los contenedores sanos. El p99 de recuperación quedó un 19,5 % por encima de la referencia. Con solo 76 lecturas en cada una de estas dos fases, los valores extremos son sensibles a unas pocas respuestas lentas.

La CPU media del servidor en estrés fue del 32,62 % y el pico observado alcanzó el 60,36 %. La RAM máxima del ensayo fue del 17,01 %, en recuperación. El Gateway y el servicio de estadísticas registraron las mayores medias de CPU entre los contenedores en estrés. Estas observaciones no bastan para identificar el origen de la subida del p99. La siguiente mejora sería separar los percentiles por ruta y medir el tiempo de las llamadas internas del Gateway para distinguir espera de red, procesamiento y consultas.

La prueba cubre lecturas de una sola cuenta con pocos datos. La caché, la red y el equipo cliente pueden influir. Para estimar la capacidad máxima harían falta mediciones adicionales con distintos tamaños de datos y perfiles de tráfico.

## Registros y capturas

En las cinco fases se conserva un ejemplo de lectura con el mismo `request_id` en el Gateway y en vehículos. En estrés, `bd899b29-0003-4778-83e7-d792f282dcdc` enlaza `GET /api/vehicles` y `GET /vehicles`. Los dos servicios devolvieron 200. Las duraciones registradas fueron de 25,328 y 7,898 ms respectivamente. La llamada interna forma parte del tiempo observado por el Gateway.

| Evidencia | Lectura |
|---|---|
| [Reposo](capturas/aws22_recursosReposo.png) | Estado previo al ensayo a las 17:18:05 UTC. |
| [Inicio de la prueba](capturas/aws23_recursosSmoke.png) | La marca de las 17:26:54 UTC cae en la fase smoke. Las 18 muestras de carga sostenida están en [load](load-detalle.json). |
| [Estrés](capturas/aws24_recursosStress.png) | Consulta posterior de las 12 muestras de la fase en PowerShell. |
| [Recuperación](capturas/aws25_recursosRecovery.png) | Consulta posterior de las 12 muestras de recuperación. |
| [Eventos JSON en AWS](capturas/aws26_logsJSON.png) | Dos peticiones distintas durante la recuperación observadas en la consola mediante SSM. |
| [Correlación en estrés](capturas/aws26_1_correlacionLogs.png) | Una misma petición identificada en dos servicios. |
| [Salud posterior](capturas/aws28_saludTrasCarga.png) | Verificación de HTTPS, Gateway y base de datos tras el ensayo. |
