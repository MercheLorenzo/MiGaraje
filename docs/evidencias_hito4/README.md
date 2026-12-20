# Hito 4 · Evidencias de despliegue y retirada

[Portada de MiGaraje](../../README.md) · [Memoria](../HITO4.md) · [Guía de reproducción](../HITO4_GUIA.md)

La demostración del **17 de diciembre de 2026** comenzó con un despliegue desde GHCR a una instancia de EC2 en Estocolmo. Una segunda versión permitió comprobar el cambio de tráfico. Sobre ese mismo commit se ensayaron la detección de deriva, la reconciliación, una reversión controlada y la recuperación. Al terminar se retiró la infraestructura temporal.

## Recorrido de la demostración

| Prueba | Qué se comprobó | Evidencia conservada |
|---|---|---|
| 1. [Primer despliegue](primer-despliegue/README.md) | La EC2 preparada pasó de cero contenedores a siete servicios de aplicación y PostgreSQL. La CI publicó las imágenes y CD comprobó sus huellas. | [Informe inicial](run-50131099170.md) · [Registro de deploy](primer-despliegue/03-despliegue.webp) |
| 2. [Actualización y deriva](blue-green-y-deriva/README.md) | La interfaz cambió a «Híbrido» y mantuvo los datos de prueba. Una modificación posterior de la etiqueta `DriftDemo` bloqueó la siguiente entrega. | [Actualización](run-50159538075-intento1-green.md) · [Bloqueo](run-50159538075-intento2-drift.md) |
| 3. [Reconciliación](reconciliacion/README.md) | Se aplicó la corrección revisada de un único recurso. El nuevo plan devolvió `0` y se reanudó el despliegue. | [Informe del intento 3](run-50159538075-intento3-reconciliado.md) |
| 4. [Reversión automática](rollback/README.md) | Una comprobación provocó el fallo de `deploy` tras activar `green`. El tráfico regresó a `blue` y apareció `ROLLBACK_OK`. | [Informe del intento 4](run-50159538075-intento4-rollback.md) · [Registro del fallo](rollback/03-rollback-ok.png) |
| 5. [Recuperación](recuperacion/README.md) | Tras retirar la simulación se activó `green`. La aplicación y la base de datos respondieron correctamente. | [Informe del intento 5](run-50159538075-intento5-recuperacion.md) |
| 6. [Retirada de AWS](retirada/README.md) | Se desactivó CD, se retiraron las claves y Terraform eliminó los 28 recursos del laboratorio. El estado quedó vacío. | [Plan definitivo](retirada/04-plan.png) · [Estado final](retirada/05-estado-vacio.png) |
| [Control de eventos](exclusiones/README.md) | Dos ejecuciones reales de CI omitieron la publicación. Una prueba local evaluó la expresión de `trust` frente a 11 contextos, incluida una CI fallida. | [Salida de la prueba local](exclusiones/resultado.txt) |

## Ejecuciones vinculadas

La [CI 50130521564](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50130521564) y el [CD 50131099170](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170) corresponden al commit `09397635314155421a372387c8a843ed6f2dd3a5`. La [CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) publicó la versión `3f75198a41a2175ad18cef58a282764111907814`.

Los cinco intentos de la segunda ejecución de CD comparten identificador. Los enlaces de la tabla abren el intento o el trabajo concreto. La hora se refiere al inicio de `trust` en UTC, según los metadatos de los trabajos de GitHub Actions.

| Intento | Hora UTC | `trust` | `audit` | `images` | `deploy` | Versión en servicio |
|---|---|---|---|---|---|---|
| [1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1) | 21:16:06 | OK | 0 | 7 digests | [OK](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154679576461) | `green` |
| [2](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/2) | 21:36:22 | OK | [2 · deriva](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692226194) | Omitido | Omitido | `green` |
| [3](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/3) | 21:51:50 | OK | 0 | 7 digests | [OK](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154703498657) | `blue` |
| [4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/4) | 22:06:31 | OK | 0 | 7 digests | [Fallo provocado](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154712807570) | `blue` restaurado |
| [5](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/5) | 22:20:41 | OK | 0 | 7 digests | [OK](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154721987160) | `green` |

El código `1` del plan de Terraform se comprobó en un directorio temporal con una configuración inválida mediante [TerraformLocal.test_gate_with_real_terraform](../../scripts/test_hito4.py). El fallo del intento 4 corresponde a una sonda de la aplicación. En ese intento el plan de infraestructura devolvió `0`.

## Continuidad y persistencia

| Registro | Primera observación de cada color desde el inicio | Muestras | Errores | Máximo |
|---|---|---:|---:|---:|
| [Actualización, 600 s](monitor-blue-green.txt) | `blue` a 0,0 s y `green` a 422,5 s | 1.199 | 0 | 656 ms |
| [Reversión, 420 s](monitor-rollback.txt) | `blue` a 0,0 s, `green` a 200,8 s y `blue` a 201,8 s | 839 | 0 | 594 ms |

El [monitor](../../scripts/hito4.py) verifica HTTP 200, `status=ok` y la cabecera de versión de `/health/ready`. El intervalo de muestreo es de aproximadamente medio segundo. Los registros de texto se han normalizado a UTF-8 respetando los SHA, tiempos y recuentos. El tiempo de sustitución registrado por `DEPLOYED` incluye la preparación de la candidata. El muestreo solo permite afirmar que las peticiones observadas respondieron correctamente.

La cuenta ficticia **Usuario Demo Hito 4** conservó el Toyota Corolla de 2022, con 45.000 km y un cambio de aceite de **90,00 €**. Se compararon el [historial inicial](primer-despliegue/08-historial.webp), la [ficha tras la actualización](blue-green-y-deriva/04-corolla.png), el [resumen tras la reversión](rollback/08-persistencia.png) y el [resumen final](recuperacion/04-resumen.png). La prueba cubre el cambio de versión con el volumen conectado. La retirada posterior eliminó ese volumen.

## Seguridad y residencia

| Control | Evidencia |
|---|---|
| Administración mediante SSM y servidor preparado | [Estado Online](primer-despliegue/10-ssm-online.png) · [HOST_READY](primer-despliegue/11-preparacion-ec2.png) |
| Entornos limitados a `main` y uso de GitHub Secrets | [Nombres y restricciones](primer-despliegue/15-entornos-github.png) · [Identidades](primer-despliegue/14-roles-iam.png) · [Permisos](../../infra/terraform/cd/iam.tf) |
| Almacenamiento y red | [Discos cifrados en eu-north-1a](primer-despliegue/12-volumenes-cifrados.png) · [Reglas de entrada vacías](primer-despliegue/13-reglas-entrada.png) · [Comprobación de S3, EC2 y EBS](primer-despliegue/01-auditoria.webp) |
| Responsabilidad compartida y tratamiento de datos | [Inventario, límites y responsabilidades](../HITO4.md#6-residencia-europea-y-protección-de-datos) · [Retirada de accesos](retirada/README.md) |
