# MiGaraje - Reversión automática tras un fallo controlado

[Índice de evidencias](../README.md) - [Memoria técnica](../../HITO4.md)

**17 de diciembre de 2026 - Hito 4 - [Issue #34](https://github.com/MercheLorenzo/MiGaraje/issues/34) - [CD 50159538075, intento 4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/4)**

El despliegue cambió el tráfico de **Blue a Green** y una comprobación de versión falló de forma deliberada. El sistema devolvió el tráfico a **Blue** y registró `ROLLBACK_OK`. GitHub Actions marcó la entrega como fallida. Durante los siete minutos de observación, las **839 muestras de disponibilidad** respondieron correctamente.

## 1. Estado de partida y alcance de la prueba

El [tercer intento de CD](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/3) había dejado activo el entorno Blue. Antes del ensayo, el frontend respondió con HTTP 200 y las dos sondas de salud devolvieron `ok`.

[Ver la comprobación inicial de Blue y las ejecuciones de CI y CD](01-estado-inicial.png)

Se reutilizaron el [commit `3f75198`](https://github.com/MercheLorenzo/MiGaraje/commit/3f75198a41a2175ad18cef58a282764111907814) y los siete digests publicados por la [CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996). Ambos entornos ejecutaron la misma versión de la aplicación. La prueba evalúa la capacidad de restaurar el entorno anterior tras un fallo de validación. La compatibilidad de una versión de código anterior con nuevas migraciones de datos queda fuera de su alcance.

## 2. Fallo inducido y respuesta del sistema

Se activó temporalmente la variable `H4_SIMULATE_FAILURE` en el entorno `production` y se repitieron todos los trabajos de CD. El [código de despliegue](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/deploy/release.py#L175-L227) comprobó la salud del candidato Green y actualizó la ruta de Nginx. A continuación, la sonda buscó deliberadamente un valor incorrecto en la cabecera `X-MiGaraje-Release`. Al fallar la comparación, el sistema restauró la ruta de Blue y verificó su respuesta.

| Trabajo del intento 4 | Resultado | Evidencia |
| --- | --- | --- |
| [trust](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154711994670) | `success` | Se validó el commit de `main`. |
| [audit](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154712080313) | `success` | Terraform devolvió `0`. La infraestructura coincidía con la configuración. |
| [images](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154712664303) | `success` | Se verificaron los siete digests de GHCR. |
| [deploy](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154712807570) | `failure` | El candidato superó las comprobaciones iniciales. La sonda simulada provocó la reversión automática. |

![Resumen del intento 4 con tres trabajos superados y deploy fallido](02-cd-intento-4.png)

El registro identifica el ensayo con el mensaje «Ensayo de fallo habilitado». La secuencia `CANDIDATE_HEALTHY`, `ROLLBACK_OK` y `FAILED ValueError` permite distinguir la recuperación correcta del servicio del rechazo de la entrega. El código de salida 1 corresponde al proceso de despliegue. La auditoría de Terraform había terminado correctamente.

![Registro del fallo deliberado y de la reversión satisfactoria](03-rollback-ok.png)

## 3. Qué observó el monitor

Se ejecutó `python -X utf8 -u scripts/hito4.py monitor 420` a través del túnel de AWS Systems Manager. El [monitor](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/scripts/hito4.py#L263-L295) consultó `/health/ready` aproximadamente cada medio segundo. Cada muestra válida exigía HTTP 200, el valor `ok` en el campo `status` y una cabecera de versión con el color y el SHA.

| Tiempo desde el inicio | Cabecera observada |
| --- | --- |
| 0,0 s | `blue-3f75198a41a2175ad18cef58a282764111907814` |
| 200,8 s | `green-3f75198a41a2175ad18cef58a282764111907814` |
| 201,8 s | `blue-3f75198a41a2175ad18cef58a282764111907814` |

![El monitor detectó el paso de Blue a Green y la vuelta a Blue](04-monitor.png)

Entre la primera observación de Green y la siguiente de Blue transcurrió **1,0 s**. Ese intervalo mide la separación entre las dos observaciones. El muestreo no permite determinar el instante exacto de cada conmutación ni descartar incidencias entre peticiones. La mayor duración de una petición fue **594 ms**. Se observaron **0 errores en 839 muestras**.

La sonda externa aceptaba cualquiera de los dos colores válidos. La comprobación interna exigió una cabecera deliberadamente incorrecta. Esto explica por qué el despliegue falló mientras el monitor externo siguió recibiendo respuestas válidas.

[Ver la monitorización junto al resultado del despliegue en PowerShell](05-monitor-y-cd.png)

## 4. Estado posterior a la reversión

Se verificó que la variable de simulación quedó en `false` en el entorno `production`.

![Comprobación de H4_SIMULATE_FAILURE desactivada](06-simulacion-desactivada.png)

| Petición | Resultado tras la reversión |
| --- | --- |
| `HEAD /` | HTTP 200 y la misma cabecera Blue registrada al inicio. |
| `GET /health/live` | El gateway respondió con `status=ok`. |
| `GET /health/ready` | El servicio y la base de datos respondieron con `ok`. |
| `GET /api/auth/me` sin token | HTTP 401 con autenticación Bearer. |

![Blue restaurado, sondas correctas y acceso anónimo rechazado](07-blue-restaurado.png)

La cuenta **Usuario Demo Hito 4** conservó el vehículo de prueba, un Toyota Corolla registrado como «Vehículo Demo AWS». El resumen muestra el cambio de aceite del 17 de diciembre a los 45.000 km y el gasto total de **90,00 €**.

![Resumen de la cuenta de demostración con la intervención y su importe tras la reversión](08-persistencia.png)

[Ver la recuperación en el intento 5](../recuperacion/README.md).
