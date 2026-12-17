# MiGaraje. Hito 4 de Cloud Computing

**Mercedes Lorenzo Aragón**
Máster Universitario en Ingeniería Informática, Universidad de Granada
Cloud Computing, Fundamentos e Infraestructuras. Curso 2026–2027

El [enunciado del Hito 4](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito4.md) pide desplegar desde GHCR tras superar CI, comprobar la infraestructura antes de cada entrega, limitar permisos y justificar la región europea. MiGaraje resuelve estas cuatro tareas con GitHub Actions, Terraform y una EC2 temporal en Estocolmo.

**Estado de la entrega.** El código y las pruebas locales están preparados. La demostración en la cuenta de AWS, los enlaces de Actions y la retirada del laboratorio quedan pendientes de ejecución. La [guía paso a paso](HITO4_GUIA.md) explica cómo obtenerlos y el [registro de evidencias](evidencias_hito4/README.md) permite documentar los resultados.

### Correspondencia con los siete issues

El número del título sigue la planificación de la asignatura. El enlace apunta al número real de GitHub, que debe utilizarse en los commits y en el pull request.

| Título | GitHub | Trabajo y criterio de comprobación |
|---|---|---|
| 18 | [#31](https://github.com/MercheLorenzo/MiGaraje/issues/31) | Preparar AWS y Compose. La EC2 recibe siete imágenes y conserva las cinco bases de la aplicación. |
| 19 | [#32](https://github.com/MercheLorenzo/MiGaraje/issues/32) | Separar los permisos de auditoría y despliegue. Verificar roles, secretos de entorno y acceso por SSM. |
| 20 | [#33](https://github.com/MercheLorenzo/MiGaraje/issues/33) | Enlazar CI con CD y verificar el commit y las siete huellas antes de desplegar. |
| 21 | [#34](https://github.com/MercheLorenzo/MiGaraje/issues/34) | Sustituir contenedores, comprobar salud, medir disponibilidad y ensayar la reversión. |
| 22 | [#35](https://github.com/MercheLorenzo/MiGaraje/issues/35) | Bloquear la entrega ante error o diferencias. Demostrar la deriva y su corrección. |
| 23 | [#36](https://github.com/MercheLorenzo/MiGaraje/issues/36) | Acreditar ubicación y cifrado. Delimitar las responsabilidades y los riesgos para los datos. |
| 24 | [#37](https://github.com/MercheLorenzo/MiGaraje/issues/37) | Reunir evidencias de las ejecuciones, revisar la entrega y retirar los recursos temporales. |

## 1. Infraestructura y persistencia

El [Hito 3](HITO3.md) terminó con 20 recursos eliminados. La recreación de la instancia es un paso inicial del laboratorio. Una vez preparado el entorno, cada cambio de aplicación sigue el camino automático de CD. Si faltan recursos, la auditoría detiene la entrega.

### Qué se reutiliza

La nueva [configuración de Terraform](../infra/terraform/cd/main.tf) utiliza los módulos de red, almacenamiento y cómputo de H3. Para evitar que una nueva publicación de Ubuntu provoque un reemplazo inesperado, el módulo de cómputo acepta una AMI fija. El uso anterior conserva su comportamiento por defecto.

| Recurso | Configuración del Hito 4 |
|---|---|
| Estado remoto | Bucket privado de H3, clave independiente `migaraje/hito4/terraform.tfstate`, cifrado SSE-S3, versionado y bloqueo nativo. |
| Red | VPC 10.44.0.0/16, subred pública para salida a Internet y otra aislada. El grupo de seguridad carece de entradas. |
| Cómputo | Ubuntu 24.04 x86_64 sobre m7i-flex.large en eu-north-1a. IMDSv2 obligatorio, disco raíz cifrado de 24 GiB. |
| Datos | Segundo EBS gp3 cifrado de 20 GiB. PostgreSQL escribe en `/mnt/migaraje-data/postgres`. |
| Administración | Systems Manager, sin clave SSH. El proxy del host escucha en 127.0.0.1:8081 y se accede mediante un túnel. |

### Cómo se separan aplicación y datos

El [arranque del servidor](../infra/terraform/cd/bootstrap.sh.tftpl) identifica el EBS por su ID y monta el sistema de archivos. Instala Docker, Compose, Nginx y boto3. El servidor queda preparado para recibir una versión. El arranque de H4 prescinde de clonar el repositorio y de construir código en la nube.

[Compose de PostgreSQL](../deploy/compose.db.yaml) arranca la base en un proyecto independiente. En la primera ejecución se resuelve PostgreSQL 17 y se conserva su digest en EBS. Un proceso de inicialización crea únicamente las bases ausentes. Los datos sobreviven a los cambios de versión. Un `destroy` del laboratorio sí elimina el volumen.

## 2. Del commit a los contenedores

La [integración continua](../.github/workflows/ci.yml) ejecuta las pruebas de los seis servicios, el análisis de calidad, las comprobaciones del frontend y la integración HTTP. El nuevo trabajo `h4-checks` añade la validación de Terraform y los contratos de despliegue. La publicación espera a que se superen todos estos controles.

### Cómo se identifica una versión

Cada ejecución de Buildx publica una imagen con la etiqueta `sha-<SHA completo>` y guarda por separado su digest, la huella SHA-256 del contenido publicado. Una etiqueta se puede reasignar. Por eso se exige que GHCR devuelva exactamente la huella producida por esa ejecución de CI. Los siete archivos de huellas se conservan siete días.

El [workflow de CD](../.github/workflows/cd.yml) recibe el evento [workflow_run](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run). La versión procede de `github.event.workflow_run.head_sha`. En dos momentos se contrasta con la punta actual de main para evitar que una ejecución antigua sobrescriba otra más reciente.

| Trabajo | Qué debe probar para dejar pasar al siguiente |
|---|---|
| trust | CD habilitado, repositorio de origen exacto, workflow de CI previsto, evento push, rama main y conclusión success. Comprueba también el SHA descargado. |
| audit | Asume el rol de lectura. Comprueba S3, ejecuta Terraform y verifica la EC2, los dos discos y la ausencia de entradas de red. |
| images | Obtiene los siete archivos del ID de ejecución de CI. Consulta las etiquetas de GHCR y rechaza cualquier ausencia o diferencia. Este trabajo carece de credenciales AWS. |
| deploy | Revalida main, transmite la configuración temporal y envía la orden restringida por SSM. Espera la respuesta de la instancia y comprueba el SHA activo. |

[El programa del runner](../deploy/pipeline.py) publica un resumen con los resultados y las referencias verificadas. Solo CI tiene permiso de escritura en paquetes. CD utiliza el [token temporal de GitHub](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) para leerlos. Una ejecución manual de CI sirve de diagnóstico y queda excluida del despliegue.

## 3. Actualización inmutable y recuperación

El [programa de despliegue](../deploy/release.py) mantiene dos proyectos Compose, blue y green, en una sola EC2. Uno sirve la versión activa mientras se inicia el otro. Ambos utilizan el mismo PostgreSQL y redes Docker distintas. El proxy Nginx del host elige el destino del tráfico.

### Secuencia de una actualización

**1. Descargar.** La EC2 inicia sesión en GHCR con una configuración temporal en memoria. Descarga las siete imágenes por digest. Si falta una, la actualización acaba antes de sustituir contenedores. El bloqueo local con flock complementa la exclusión mutua de GitHub Actions.

**2. Preparar.** [Compose de producción](../deploy/compose.production.yaml) utiliza las imágenes de Vehicles, Maintenance, Planning, Gateway y Notifications para ejecutar sus cinco migraciones Alembic. Statistics no tiene base propia. Cada servicio espera sus dependencias y el frontend espera al Gateway y a Notifications.

**3. Probar.** La candidata escucha en 127.0.0.1:18081 o 127.0.0.1:28081. La prueba comprueba siete estados healthy, el HTML de MiGaraje, las rutas de salud del Gateway y la denegación de una petición anónima a `/api/auth/me` con HTTP 401.

**4. Cambiar el tráfico.** Se valida Nginx y se recarga la configuración. La cabecera `X-MiGaraje-Release` permite confirmar el color y el commit a través del puerto estable 8081. Solo la versión activa inicia nuevos barridos periódicos de notificaciones.

**5. Confirmar o revertir.** Tras superar las sondas se guardan las referencias de las versiones actual y anterior y se detiene el proyecto antiguo. Un fallo previo al cambio descarta la candidata. Un fallo de validación posterior restaura el destino anterior, repite las sondas y devuelve un error a Actions. En el primer despliegue todavía no existe una versión anterior.

### Límites de la estrategia

La EC2, el proxy y PostgreSQL son puntos únicos de fallo. Las dos versiones necesitan memoria simultáneamente. La reversión cubre los contenedores y el tráfico. Las migraciones ya aplicadas permanecen. Para cambios de esquema se requieren migraciones compatibles con ambas versiones y una copia probada antes de cualquier operación destructiva.

## 4. Auditoría del Reconciler Pattern

Terraform describe el estado deseado. Durante el plan, el proveedor consulta AWS y compara la infraestructura observada con la configuración y el estado remoto. El trabajo de auditoría utiliza el mismo directorio, proveedor bloqueado, AMI, identificadores y bucket que el aprovisionamiento local.

```bash
terraform plan -detailed-exitcode -input=false -no-color -lock-timeout=90s
```

El [contrato de Terraform](https://developer.hashicorp.com/terraform/cli/commands/plan#detailed-exitcode) diferencia tres resultados. El workflow desactiva el envoltorio de setup-terraform. Python recoge directamente el código del proceso antes de escribir el resumen.

| Código | Interpretación | Decisión de CD |
|---|---|---|
| 0 | No hay cambios planificados. | Comprobar residencia, red y cifrado. Después verificar GHCR. |
| 1 | La operación ha fallado. Puede haber un problema de sesión, permisos, configuración o bloqueo. | Detener. Corregir la causa y repetir la auditoría. |
| 2 | Terraform propone cambios. Puede ser deriva manual, código nuevo o infraestructura ausente. | Detener. Revisar el plan local y decidir si se restaura o se cambia el estado deseado. |

### Por qué se bloquea el despliegue

El [backend S3](https://developer.hashicorp.com/terraform/language/backend/s3) utiliza un objeto de bloqueo separado con sufijo .tflock. El rol auditor puede manipular ese objeto y leer el estado de H4. No dispone de permisos para escribir el estado ni modificar EC2. El plan completo se captura en memoria y se excluye de los registros públicos.

La reconciliación exige una revisión independiente del operador. El experimento cambia la etiqueta DriftDemo y comprueba que CD omite la descarga de imágenes y el despliegue. Tras revisar y aplicar la corrección, el plan debe volver a cero.

**Alcance.** Un plan limpio cubre las propiedades gestionadas por Terraform. La comprobación adicional de las reglas de entrada permite detectar una apertura de red ajena a las reglas declaradas. Las sondas de aplicación se encargan del estado interno de los contenedores.

## 5. Identidad, secretos y permisos

El proyecto usa el Free Plan de AWS. La [política de los proyectos](https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html) bloquea las operaciones `iam:*Provider*`, incluida la creación del proveedor OIDC de GitHub. Se aplica la alternativa del issue #32, con dos usuarios técnicos sin consola y dos roles separados en la [configuración IAM](../infra/terraform/cd/iam.tf).

Cada usuario tiene una clave propia en su entorno de GitHub y carece de políticas directas. El rol correspondiente confía en ese usuario de la misma cuenta mediante [STS AssumeRole](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html). El workflow solicita sesiones de 15 minutos para auditoría y 35 para despliegue. Los nombres de sesión permiten rastrear la ejecución.

GitHub limita ambos entornos a main. AWS verifica la identidad IAM, pero carece de prueba criptográfica de la rama y del repositorio. Una clave filtrada permite solicitar sesiones fuera de GitHub. Hay que proteger main, revisar los workflows, retirar ambas claves al terminar y revocar las sesiones si hay indicios de exposición.

| Identidad | Alcance efectivo y límites |
|---|---|
| Operadora local | Crea y retira infraestructura con su sesión temporal. Revisa cambios de red, costes, políticas y acciones de Terraform fuera de CD. |
| migaraje-h4-audit | Lee estado, S3, EC2, usuarios técnicos, roles y documentos de H4. Escribe y elimina solo el bloqueo de S3. |
| migaraje-h4-deploy | Envía únicamente el documento de la entrega al ID de EC2 previsto. Crea y elimina parámetros temporales sin sobrescribirlos. No administra IAM ni lee el estado. |
| migaraje-h4-ssm-role | Gestiona la conexión SSM de la instancia. Se restringe la lectura general de parámetros de la política estándar al prefijo de tránsito de H4. |

Las operaciones de descripción de EC2 y la [consulta del resultado de SSM](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ssm.html) que exigen recurso global se acotan a Estocolmo. El [documento de SSM](../infra/terraform/cd/ssm.tf) solo admite un identificador de ejecución numérico con guion. Su contenido queda ligado al plan revisado.

### Recorrido de las credenciales

GitHub Environment Secrets es el origen persistente de las tres claves de la aplicación. El runner las envía con un token temporal de GHCR mediante un [SecureString de tránsito](https://docs.aws.amazon.com/systems-manager/latest/userguide/secure-string-parameter-kms-encryption.html) en Estocolmo. La EC2 lo elimina tras leerlo y el runner intenta limpiarlo también al terminar. La orden remota contiene solo el identificador de ejecución.

Los secretos existen durante la ejecución en la memoria y en la configuración privada de los contenedores. Un administrador de Docker puede verlos. Se debe restringir ese acceso y evitar compartir inspecciones completas, estados, trazas, variables o volcados.

## 6. Residencia europea y protección de datos

La [tabla de regiones de AWS](https://docs.aws.amazon.com/global-infrastructure/latest/regions/aws-regions.html) identifica eu-north-1 como Estocolmo, Suecia. El proveedor, el backend y los clientes regionales del despliegue utilizan esa región. CD comprueba la ubicación de S3, la zona de la EC2 y la de sus dos volúmenes cifrados. El estado de Terraform contiene metadatos de infraestructura y se trata por separado de las bases de negocio.

### Reparto de responsabilidades

El [modelo de responsabilidad compartida](https://aws.amazon.com/compliance/shared-responsibility-model/) asigna al proyecto tareas concretas por utilizar EC2.

| Ámbito | AWS | MiGaraje |
|---|---|---|
| Infraestructura | Seguridad física, hardware y capa de virtualización. | Elegir región, limitar la red, actualizar Ubuntu, Docker e imágenes y revisar las políticas IAM. |
| Almacenamiento | Proporcionar EBS, S3 y mecanismos de cifrado. | Habilitar el cifrado, restringir permisos, revisar copias, probar recuperación y borrado. |
| Aplicación | Operar los servicios de identidad y administración contratados. | Validar JWT y roles en el Gateway, aislar usuarios y proteger llamadas internas con clave compartida. |

### Inventario, conservación y límites

Las cinco bases tratan cuentas, correo, identificadores de vehículos, mantenimientos, costes, reglas y avisos. Los registros también pueden contener identificadores. En la práctica se usarán datos ficticios, SMTP desactivado y capturas sin datos de cuenta. Docker limita los registros de cada contenedor a dos archivos de 5 MB. Se retirarán los datos de laboratorio al finalizar la demostración.

Las correcciones o supresiones deben comprobarse en el perfil, los registros vinculados, las notificaciones y cualquier copia. El borrado integral y la restauración de copias no están certificados. El control de GitHub, GHCR y los servicios de identidad puede procesar metadatos fuera de Suecia.

La residencia europea aporta una evidencia concreta. Para utilizar datos personales reales habría que justificar finalidad y base jurídica, informar a los usuarios, atender sus derechos y revisar conservación, encargados, incidentes y transferencias internacionales conforme al [RGPD](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX%3A32016R0679), en especial sus artículos 5, 6, 12 a 22, 25, 28, 32 a 34 y 44 a 49.
