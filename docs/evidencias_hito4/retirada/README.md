# Retirada de la infraestructura temporal

[Índice de evidencias](../README.md) - [Recuperación previa](../recuperacion/README.md) - [Configuración de Terraform](../../../infra/terraform/cd/main.tf)

El 17 de diciembre de 2026 se desactivó el despliegue y se retiró la infraestructura creada para la demostración en Estocolmo. Los resultados siguientes proceden de las capturas y de la salida de PowerShell. Los extractos excluyen cuentas, ARN, credenciales e identificadores de los recursos.

## 1. Detener la automatización y revocar accesos

1. Se comprobó [`H4_ENABLED=false`](01-cd-desactivado.png). La simulación de fallo ya estaba desactivada.
2. La consulta de órdenes SSM pendientes o en ejecución devolvió una lista vacía. Se [detuvo la EC2](02-ec2-detenida.png) antes de retirar los recursos.
3. Se revocaron las claves de los usuarios técnicos. La [consulta de IAM](03-claves.png) devolvió `0` para auditoría y `0` para despliegue.
4. De `h4-audit` y `production` se retiraron `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` y `AWS_ROLE_ARN`. El [listado de GitHub](07-entornos.png) muestra los nombres restantes. Se conservaron `TF_BUCKET` y los tres secretos de aplicación de `production`.

## 2. Revisar y aplicar el plan

Se comparó el [inventario de Terraform](08-inventario.png) con el [plan guardado de retirada](04-plan.png) del directorio `infra/terraform/cd`. El plan enumeró 28 recursos gestionados. Se aplicó ese mismo plan tras revisarlo.

```text
Plan: 0 to add, 0 to change, 28 to destroy.
Apply complete! Resources: 0 added, 0 changed, 28 destroyed.
```

El registro contiene las 28 confirmaciones de eliminación previstas, incluida la del volumen independiente de PostgreSQL. El disco raíz tenía configurado `delete_on_termination = true`. El proceso finalizó con código `0`.

A continuación, `terraform state list` devolvió una lista vacía. Una segunda consulta con `terraform plan -destroy -detailed-exitcode` mostró `No changes. No objects need to be destroyed.` y devolvió `0`.

![Estado de Terraform vacío y plan de retirada sin objetos pendientes](05-estado-vacio.png)

## 3. Contrastar el resultado con AWS

Las consultas de solo lectura se realizaron en `eu-north-1`. La primera consulta de discos falló al construir un filtro de PowerShell. La comprobación definitiva enumeró los volúmenes de la región sin ese filtro.

| Consulta | Resultado observado |
|---|---:|
| Instancias `migaraje-h4-ec2` en estados distintos de `terminated` | 0 |
| Volúmenes EBS de la región | 0 |
| Instantáneas EBS propias en la región | 0 |
| Direcciones IP elásticas asignadas en la región | 0 |
| [Parámetros SSM bajo `/migaraje/h4/run/`](06-ssm.png) | 0 |

Extracto de la última comprobación en PowerShell, con el perfil del laboratorio y ambas variables regionales configuradas para Estocolmo.

```text
aws ec2 describe-volumes --query "length(Volumes)" --output json
0
aws ec2 describe-snapshots --owner-ids self --query "length(Snapshots)" --output json
0
aws ec2 describe-addresses --query "length(Addresses)" --output json
0
```

## 4. Recursos conservados y límites

El bucket S3 privado, creado por separado en el Hito 3, quedó fuera del plan. Conserva el estado de Terraform bajo una clave específica de H4 y sus versiones, que pueden generar consumo de almacenamiento. Ese estado contiene metadatos de infraestructura. El volumen de datos de PostgreSQL se eliminó con el laboratorio y la información de la cuenta de demostración no se recupera recreando la EC2.

Las consultas documentan los servicios y la región indicados. La facturación total y los recursos de otras regiones quedan fuera de esta comprobación.

[Volver a la memoria técnica](../../HITO4.md)
