# MiGaraje - Primer despliegue automático en AWS

[Índice de evidencias](../README.md) - [Memoria técnica](../../HITO4.md)

**17 de diciembre de 2026 - Hito 4 - Versión blue**

Tras la fusión de la [PR #38](https://github.com/MercheLorenzo/MiGaraje/pull/38), la integración continua publicó siete imágenes en GHCR. El flujo de despliegue verificó la infraestructura y los siete digests antes de activar la versión en EC2. El identificador de versión de la respuesta HTTP coincide con el commit que pasó la CI.

| Referencia | Resultado |
| --- | --- |
| [Commit de main](https://github.com/MercheLorenzo/MiGaraje/commit/09397635314155421a372387c8a843ed6f2dd3a5) | `09397635314155421a372387c8a843ed6f2dd3a5` |
| [MiGaraje CI - 50130521564](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50130521564) | Evento `push` en `main`. Los 30 trabajos finalizaron correctamente, incluidas las siete publicaciones. |
| [MiGaraje CD - 50131099170](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170) | Evento `workflow_run`. Los cuatro trabajos finalizaron correctamente en 3 min 28 s en total. |
| Versión servida por Nginx | `blue-09397635314155421a372387c8a843ed6f2dd3a5` |
| Medición en reposo | 60 muestras de disponibilidad en 30 s. Cero errores observados y duración máxima de petición de 157 ms. |

## 1. Qué activó el despliegue

El [flujo CD de esta versión](https://github.com/MercheLorenzo/MiGaraje/blob/09397635314155421a372387c8a843ed6f2dd3a5/.github/workflows/cd.yml) exige que la CI de un `push` a `main` termine correctamente y que `H4_ENABLED` esté activado. El trabajo [trust](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170/job/154578329594) validó el commit de origen.

En la [CI de la rama de trabajo](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50118221071) y en la [CI de la PR](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50129201270), ambas para el commit `4793074`, se omitió el trabajo de publicación de imágenes. Estas dos omisiones explican el recuento de comprobaciones de la PR. La publicación se ejecutó al integrar el cambio en `main`.

## 2. Preparación y auditoría de la infraestructura

### Comprobaciones antes de activar el despliegue

AWS Systems Manager indicó que la instancia estaba [en línea](10-ssm-online.png). En la sesión remota se comprobó que Docker y Nginx estaban activos, que Docker Compose estaba instalado y que el volumen de datos de 20 GiB estaba montado en `/mnt/migaraje-data`. La marca `HOST_READY` confirmó que la preparación había terminado. En ese momento `docker ps` todavía estaba vacío.

![Instancia preparada con Docker, Nginx y almacenamiento montado](11-preparacion-ec2.png)

| Control | Evidencia previa al despliegue |
| --- | --- |
| Almacenamiento | [Dos volúmenes EBS de tipo gp3](12-volumenes-cifrados.png), de 24 y 20 GiB, en uso y cifrados en `eu-north-1a`. |
| Red | [La lista de reglas de entrada del grupo de seguridad](13-reglas-entrada.png) estaba vacía. La conexión de administración se realizó mediante SSM. |
| Identidades | [Dos usuarios de automatización y tres roles de IAM](14-roles-iam.png) separan la auditoría, el despliegue y la instancia. El alcance de los permisos se puede consultar en las [políticas de Terraform](https://github.com/MercheLorenzo/MiGaraje/blob/09397635314155421a372387c8a843ed6f2dd3a5/infra/terraform/cd/iam.tf). |
| Entornos de GitHub | [La comprobación de los entornos y sus secretos](15-entornos-github.png) confirmó que `h4-audit` y `production` estaban restringidos a `main`. El listado muestra únicamente los nombres de los secretos. |

### Auditoría automática en GitHub Actions

El trabajo [audit](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170/job/154578400645) ejecutó `terraform plan -detailed-exitcode` y obtuvo **0**. El estado observado coincidía con la configuración en el momento de la auditoría. El flujo pudo continuar.

| Recurso | Comprobación superada |
| --- | --- |
| S3 del estado de Terraform | Región `eu-north-1`, versionado, cifrado SSE-S3 y bloqueo del acceso público. |
| EC2 | Zona `eu-north-1a`, IMDSv2 obligatorio y grupo de seguridad sin reglas de entrada. |
| EBS | Dos volúmenes cifrados en la zona de la instancia. |

La auditoría documenta la ubicación y los controles de estos recursos. La evaluación de privacidad también debe considerar los accesos, la conservación de datos y los servicios externos.

![Resultado de la auditoría previa de AWS y Terraform](01-auditoria.webp)

## 3. Trazabilidad de las imágenes y despliegue

El trabajo [images](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170/job/154579056730) contrastó las siete etiquetas `sha-09397635314155421a372387c8a843ed6f2dd3a5` de GHCR con los digests generados en CI. La captura incluye los valores SHA-256 completos de los seis servicios y el frontend.

![Contraste entre las siete etiquetas y los digests de CI](02-digests.webp)

El trabajo [deploy](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170/job/154579285306) volvió a verificar el commit y ejecutó la actualización mediante AWS Systems Manager. La candidata superó las comprobaciones y quedó activa.

```text
CANDIDATE_HEALTHY
HEALTH_OK frontend gateway live ready auth401 services=7
DEPLOYED blue 09397635314155421a372387c8a843ed6f2dd3a5 55
```

El trabajo completo de despliegue duró 2 min 1 s. El valor final de 55 s corresponde al tiempo medido por la función [rollout](https://github.com/MercheLorenzo/MiGaraje/blob/09397635314155421a372387c8a843ed6f2dd3a5/deploy/release.py#L176-L236). La indisponibilidad durante una actualización se mide por separado.

![Registro de activación de la versión blue](03-despliegue.webp)

La comprobación de Docker en EC2 mostró **ocho contenedores en estado `healthy`**. Siete pertenecían a la aplicación y el octavo a PostgreSQL. Los cinco contenedores temporales de migración terminaron con código 0. La captura incluida identifica las imágenes en ejecución. La comprobación de digests completos figura en el registro de CI y CD anterior.

[Ver las imágenes en ejecución en EC2](04-contenedores.webp)

## 4. Acceso, salud y autenticación

El acceso desde el navegador se realizó mediante un túnel de Session Manager entre el puerto local 8081 y el puerto 8081 de EC2. Las comprobaciones desde la instancia y desde Windows devolvieron la misma versión.

| Petición | Resultado observado |
| --- | --- |
| `HEAD /` | HTTP 200 y cabecera `X-MiGaraje-Release` con el color y el commit esperados. |
| `GET /health/live` | El Gateway devolvió `status=ok`. |
| `GET /health/ready` | El Gateway devolvió `status=ok` y `database=ok`. |
| `GET /api/auth/me` sin sesión | HTTP 401 y solicitud de autenticación Bearer. La ruta protegida rechazó el acceso anónimo. |

[Consultar las respuestas HTTP desde EC2](05-salud-ec2.webp)

El [monitor](https://github.com/MercheLorenzo/MiGaraje/blob/09397635314155421a372387c8a843ed6f2dd3a5/scripts/hito4.py#L263-L295) consultó `/health/ready` durante 30 segundos, aproximadamente cada medio segundo. La versión permaneció en `blue` durante toda la prueba. Este resultado sirve como referencia para la siguiente actualización. La medición solo cubre la ventana observada.

![Sesenta muestras sin errores observados en la versión blue](06-monitor-blue.webp)

## 5. Persistencia entre sesiones y datos de referencia

La prueba se realizó con la cuenta ficticia **Usuario Demo Hito 4**. Se registraron un vehículo y una intervención. El historial y el resumen mostraron el mismo importe. Al cerrar la sesión y volver a entrar en esa cuenta, se comprobó que el Toyota Corolla y los 90,00 € seguían disponibles en la versión `blue`. Esta comprobación manual establece la referencia para comparar los datos después de cambiar de versión.

| Dato de control | Resultado en blue |
| --- | --- |
| [Vehículo de prueba](07-vehiculo.webp) | Vehículo Demo AWS, Toyota Corolla de 2022, 45.000 km. La tarjeta muestra el combustible con la etiqueta `hybrid`. |
| [Intervención](08-historial.webp) | Cambio de aceite del 17 de diciembre de 2026, 45.000 km y 90,00 €. |
| Resumen | 1 vehículo, 90,00 € de gasto total y la intervención en la lista de últimas operaciones. |

![Resumen de la cuenta ficticia en la primera versión desplegada](09-resumen-blue.webp)

## 6. Alcance de la verificación

Las 24 [pruebas locales del Hito 4](https://github.com/MercheLorenzo/MiGaraje/blob/09397635314155421a372387c8a843ed6f2dd3a5/scripts/test_hito4.py) pasaron con las opciones `--compose --terraform`. La prueba de Terraform utilizó un estado local temporal y obtuvo los códigos 0, 2 y 1 en los escenarios previstos. Las pruebas de conmutación y reversión emplearon dobles de prueba.

El [siguiente experimento](../blue-green-y-deriva/README.md) utilizó un cambio visible en el frontend para comprobar la actualización y la persistencia. El [ensayo de reversión](../rollback/README.md) verificó la restauración del tráfico en AWS.
