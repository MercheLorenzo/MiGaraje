# MiGaraje - Reconciliación de la infraestructura con Terraform

[Índice de evidencias](../README.md) - [Memoria técnica](../../HITO4.md)

**17 de diciembre de 2026 - Hito 4 - Prueba de deriva y reconciliación - [Issue #35](https://github.com/MercheLorenzo/MiGaraje/issues/35)**

La auditoría de GitHub Actions bloqueó el segundo intento de despliegue porque el valor de una etiqueta de EC2 difería de la configuración de Terraform. Tras revisar y aplicar el plan de corrección, el plan local y la auditoría de GitHub Actions devolvieron **0**. El tercer intento completó el despliegue y MiGaraje respondió en el entorno `blue`.

## 1. Qué cambió entre los tres intentos

La [CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) generó las imágenes del [commit `3f75198`](https://github.com/MercheLorenzo/MiGaraje/commit/3f75198a41a2175ad18cef58a282764111907814). Los tres intentos de CD utilizaron ese mismo commit. La diferencia entre los intentos 2 y 3 fue la corrección de la etiqueta `DriftDemo`.

| Intento del CD 50159538075 | Plan en la auditoría | Resultado del despliegue | Versión en servicio |
| --- | --- | --- | --- |
| [1 - Actualización](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1) | `0` | Correcto | `green-3f75198…` |
| [2 - Deriva inducida](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/2) | `2` | Bloqueado antes de verificar las imágenes | `green-3f75198…` |
| [3 - Reconciliación](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/3) | `0` | Correcto | `blue-3f75198…` |

## 2. Revisión y aplicación del plan

El [valor declarado en Terraform](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/infra/terraform/cd/main.tf#L75) era `terraform-managed`. Tras el cambio manual en AWS, la etiqueta de la instancia tenía el valor `manual-h4`. El plan de reconciliación se guardó localmente en `reconciliar.tfplan` y devolvió el código **2**.

La revisión con `terraform show` confirmó una actualización de la instancia existente. Las entradas de `tags` y `tags_all` reflejaban el mismo cambio. Los extractos de terminal de esta sección omiten los identificadores y las salidas de infraestructura.

```text
# module.compute.aws_instance.app will be updated in-place
    ~ "DriftDemo" = "manual-h4" -> "terraform-managed"

Plan: 0 to add, 1 to change, 0 to destroy.
```

Tras comprobar el alcance del plan, se ejecutó localmente `terraform apply reconciliar.tfplan` desde el módulo de CD. Terraform completó la modificación en **3 segundos** y terminó con código **0**.

```text
Apply complete! Resources: 0 added, 1 changed, 0 destroyed.
```

La detección de deriva y el bloqueo de la entrega fueron automáticos. La corrección de la infraestructura requirió revisar y ejecutar el plan desde la sesión autorizada de Terraform. El flujo de CD no ejecutó `terraform apply`.

## 3. Verificación en AWS y en Terraform

La consulta a EC2 confirmó que la etiqueta `DriftDemo` volvía a tener el valor `terraform-managed`.

![Consulta de la etiqueta DriftDemo en AWS después de la corrección](01-etiqueta-restaurada.png)

Un segundo `terraform plan -detailed-exitcode` devolvió **0** y mostró este resultado.

```text
No changes. Your infrastructure matches the configuration.
```

La consulta a AWS comprueba la corrección de la etiqueta concreta. El nuevo plan comprueba si Terraform sigue proponiendo cambios en el conjunto de recursos gestionados.

## 4. Reanudación de la entrega

Se repitieron los cuatro trabajos del CD sobre el mismo commit. El tercer intento terminó correctamente en **3 min 48 s**, según el resumen de Actions.

| Trabajo | Resultado verificado |
| --- | --- |
| [trust](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154702383215) | Se validó el commit de `main`. |
| [audit](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154702472078) | El plan devolvió `0`. Se comprobaron el estado en S3, la instancia en `eu-north-1a`, IMDSv2, el grupo de seguridad sin entradas y el cifrado de ambos volúmenes EBS. |
| [images](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154703297367) | Se contrastaron los siete digests de CI con las imágenes de GHCR. |
| [deploy](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154703498657) | Se activó `blue` y se verificaron los siete servicios, el frontend, el gateway y el rechazo de la petición sin autenticación. |

![Tercer intento de MiGaraje CD con los cuatro trabajos superados](02-cd-intento-3.png)

Extracto del informe filtrado del intento 3.

```text
terraform plan -detailed-exitcode = 0
HEALTH_OK frontend gateway live ready auth401 services=7
DEPLOYED blue 3f75198a41a2175ad18cef58a282764111907814 65
```

Los **65 segundos** corresponden al tiempo que midió el [script de despliegue](https://github.com/MercheLorenzo/MiGaraje/blob/3f75198a41a2175ad18cef58a282764111907814/deploy/release.py#L175-L236) durante la sustitución. La medición no permite determinar el tiempo de indisponibilidad. El paso de `green` a `blue` corresponde a la alternancia de entornos al desplegar de nuevo el mismo commit.

## 5. Comprobación del servicio y de los datos

A través del túnel de AWS Systems Manager, el frontend respondió con HTTP 200 y la cabecera `X-MiGaraje-Release` coincidió con el registro del despliegue. El gateway respondió correctamente en `/health/live` y la sonda `/health/ready` confirmó la conexión con la base de datos.

![Versión blue activa y comprobaciones de salud correctas](03-servicio-blue.png)

En la prueba anterior, la cuenta **Usuario Demo Hito 4** tenía registrado un Toyota Corolla y un cambio de aceite de 90,00 €. Tras el nuevo despliegue, el resumen conservaba **1 vehículo y 90,00 € de gasto total**.

![Resumen de la cuenta de demostración con un vehículo y un gasto de 90 euros](04-resumen-demo.png)

[Continuar con el ensayo de reversión](../rollback/README.md).
