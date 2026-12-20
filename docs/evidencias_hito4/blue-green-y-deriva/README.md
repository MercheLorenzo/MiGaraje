# MiGaraje · Despliegue blue-green y detección de deriva

[Índice de evidencias](../README.md) · [Memoria técnica](../../HITO4.md)

**17 de diciembre de 2026 · Hito 4 · Pruebas de actualización y auditoría**

MiGaraje cambió de `blue` a `green` durante una medición de diez minutos. Las 1.199 peticiones de comprobación respondieron correctamente. Después se modificó a mano una etiqueta de EC2. La siguiente auditoría detectó la diferencia, bloqueó la entrega y dejó en servicio la versión `green`.

| Ejecución | Resultado | Versión servida tras la prueba |
| --- | --- | --- |
| [Primer despliegue · CD 50131099170](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170) | Despliegue inicial correcto | `blue-0939763…` |
| [CD 50159538075 · intento 1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1) | Los cuatro trabajos finalizaron correctamente | `green-3f75198…` |
| [CD 50159538075 · intento 2](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/2) | La auditoría bloqueó la entrega por deriva | `green-3f75198…` |

## 1. Actualización del frontend

La [PR #39](https://github.com/MercheLorenzo/MiGaraje/pull/39) cambió la presentación del combustible en las fichas de vehículos. Este cambio permitió reconocer la nueva versión desde la interfaz. Tras las [comprobaciones de la PR](01-pr-39.png), la [CI de main](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) completó la compilación, las pruebas y la publicación de las siete imágenes del [commit 3f75198](https://github.com/MercheLorenzo/MiGaraje/commit/3f75198a41a2175ad18cef58a282764111907814).

### Disponibilidad durante el cambio

Con el túnel de AWS Systems Manager abierto, se ejecutó el [monitor de MiGaraje](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/scripts/hito4.py#L263) durante 600 segundos. El monitor consultó `/health/ready` aproximadamente cada medio segundo. Cada muestra válida exigía una respuesta HTTP 200, el valor `ok` en el campo `status` y una cabecera `X-MiGaraje-Release` con el color y el SHA.

| Tiempo desde el inicio del monitor | Cabecera observada |
| --- | --- |
| 0,0 s | `blue-09397635314155421a372387c8a843ed6f2dd3a5` |
| 422,5 s | `green-3f75198a41a2175ad18cef58a282764111907814` |

**1.199 muestras · 0 errores observados · 656 ms de duración máxima por petición.** Los 422,5 segundos indican cuándo se observó por primera vez la nueva versión. La medición permite descartar fallos en las muestras recogidas, pero podría pasar por alto una interrupción entre dos consultas.

![Medición de disponibilidad y conmutación de blue a green](02-monitor.png)

[Ver la medición junto con los trabajos de CI](03-monitor-y-ci.png)

### Comprobación funcional con la cuenta de demostración

Tras la actualización, la cuenta **Usuario Demo Hito 4** conservaba un vehículo y un gasto total de **90,00 €**. En la ficha de «Vehículo Demo AWS» seguían figurando el Toyota Corolla de 2022 y sus 45.000 km. La etiqueta de combustible pasó de `hybrid` a **Híbrido**.

![Toyota Corolla de la cuenta de demostración con la etiqueta Híbrido](04-corolla.png)

![Resumen de la cuenta de demostración con un vehículo y 90 euros](05-resumen-demo.png)

## 2. Detección de un cambio externo en EC2

El [módulo de despliegue](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/infra/terraform/cd/main.tf#L75) fija `drift_marker` en `terraform-managed`. El [módulo de cómputo](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/infra/terraform/aws/modules/compute/main.tf#L75) asigna ese valor a la etiqueta `DriftDemo` de la instancia.

### Estado inicial y modificación manual

El primer `terraform plan -detailed-exitcode` devolvió **0**. Este extracto de la terminal omite los identificadores de los recursos.

```text
No changes. Your infrastructure matches the configuration.
```

La consulta a EC2 confirmó el valor declarado.

![Valor inicial terraform-managed de la etiqueta DriftDemo](06-etiqueta-inicial.png)

Se cambió únicamente la etiqueta de laboratorio mediante `aws ec2 create-tags`. La consulta posterior devolvió `manual-h4`. La configuración de Terraform se mantuvo intacta.

![Cambio manual de DriftDemo y comprobación del valor manual-h4](07-cambio-manual.png)

### Detección local

El segundo plan devolvió **2**. Terraform propuso actualizar la instancia existente y restaurar el valor declarado. Las apariciones del cambio en `tags` y `tags_all` corresponden a la misma etiqueta del mismo recurso.

Extracto del plan local con los identificadores de AWS omitidos.

```text
# module.compute.aws_instance.app will be updated in-place
    ~ "DriftDemo" = "manual-h4" -> "terraform-managed"

Plan: 0 to add, 1 to change, 0 to destroy.
```

### Bloqueo automático en GitHub Actions

Se repitieron todos los trabajos del CD para el mismo commit. El [registro de auditoría](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692226194) muestra que la comprobación de S3 terminó correctamente y que el plan devolvió **2**. El [código de auditoría](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/deploy/pipeline.py#L52) impidió que continuara la entrega.

| Trabajo del intento 2 | Resultado | Interpretación |
| --- | --- | --- |
| `trust` | `success` | Se validó el commit de origen. |
| `audit` | `failure` | Terraform detectó una diferencia respecto a la configuración. |
| `images` | `skipped` | Se omitió la verificación de imágenes en CD. |
| `deploy` | `skipped` | No se activó una nueva versión. |

![Auditoría de GitHub Actions con código de salida 2](08-auditoria.png)

![Segundo intento de CD con los trabajos images y deploy omitidos](09-bloqueo-cd.png)

### Estado del servicio tras el bloqueo

El frontend devolvió **HTTP 200** y mantuvo la cabecera `green-3f75198a41a2175ad18cef58a282764111907814`. El gateway respondió correctamente en `/health/live` y `/health/ready` confirmó el acceso a la base de datos.

![Versión green activa y sondas de salud correctas después del bloqueo](10-servicio-activo.png)

La prueba demuestra que el flujo detectó la deriva y evitó sustituir la versión en servicio. La auditoría se limitó a comparar el estado con la configuración. La [prueba de reconciliación](../reconciliacion/README.md) recoge la corrección y la reanudación del despliegue.
