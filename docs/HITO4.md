# Hito 4 - Despliegue continuo, reconciliación y seguridad

**Mercedes Lorenzo Aragón** - Máster Universitario en Ingeniería Informática, Universidad de Granada<br>
Cloud Computing: Fundamentos e Infraestructuras - Curso 2026–2027

El [enunciado del Hito 4](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito4.md) pide desplegar desde GHCR tras superar CI, comprobar la infraestructura antes de cada entrega, limitar permisos y justificar la región europea. MiGaraje resuelve estas cuatro tareas con GitHub Actions, Terraform y una EC2 temporal en Estocolmo.

El **17 de diciembre de 2026** se desplegaron dos versiones de la aplicación. La primera estableció la referencia en `blue`. La segunda permitió medir un cambio a `green` y ensayar el bloqueo por deriva, la reconciliación y la reversión. Tras comprobar la recuperación, se desactivó CD y se eliminaron los 28 recursos temporales. El estado remoto permanece en el bucket de S3 del Hito 3.

[Portada](../README.md) - [Índice de capturas e informes](evidencias_hito4/README.md) - [Guía de reproducción](HITO4_GUIA.md)

## Resultados por escenario

| Escenario | Evidencia y observación |
|---|---|
| [Primer despliegue](evidencias_hito4/primer-despliegue/README.md) | La [CI 50130521564](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50130521564) produjo siete imágenes del commit `0939763`. El [CD 50131099170](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170) activó `blue`. |
| [Actualización](evidencias_hito4/blue-green-y-deriva/README.md) | La [CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) originó el [CD 50159538075](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1). El primer intento activó `green` con el commit `3f75198`. El monitor registró 1.199 respuestas válidas en 600 s. |
| [Bloqueo](evidencias_hito4/run-50159538075-intento2-drift.md) y [reconciliación](evidencias_hito4/reconciliacion/README.md) | En el segundo intento, el código `2` impidió verificar imágenes y desplegar. Se corrigió una etiqueta de EC2. El tercer intento obtuvo `0` y activó `blue`. |
| [Reversión](evidencias_hito4/rollback/README.md) | En el cuarto intento, una sonda forzó el regreso a `blue`. El resultado fue `failure` en Actions y `ROLLBACK_OK` en el host. Las 839 consultas de disponibilidad respondieron durante los 420 s observados. |
| [Recuperación](evidencias_hito4/recuperacion/README.md) | El quinto intento completó los cuatro trabajos y devolvió el tráfico a `green`. El historial de la cuenta de demostración conservaba el cambio de aceite de 90,00 €. |
| [Retirada](evidencias_hito4/retirada/README.md) | Tras revocar las credenciales de despliegue se aplicó el plan de retirada. El estado quedó vacío y el plan posterior de destrucción devolvió `0`. |

Los reintentos mantuvieron el SHA de la segunda versión. El ensayo de reversión comprueba el retorno al entorno anterior con los mismos digests. La observación de respuestas correctas cada medio segundo deja abiertos los intervalos entre muestras.

### Correspondencia con los siete issues

La primera columna recoge la numeración interna. La segunda enlaza cada issue por su identificador real en GitHub. La última abre las pruebas de cada control.

| Título | GitHub | Trabajo y criterio de comprobación | Evidencia |
|---|---|---|---|
| 18 | [#31](https://github.com/MercheLorenzo/MiGaraje/issues/31) | Preparar AWS y Compose. La EC2 recibe siete imágenes y conserva las cinco bases de la aplicación. | [Ver prueba](evidencias_hito4/primer-despliegue/README.md) |
| 19 | [#32](https://github.com/MercheLorenzo/MiGaraje/issues/32) | Separar los permisos de auditoría y despliegue. Verificar roles, secretos de entorno y acceso por SSM. | [Ver prueba](evidencias_hito4/primer-despliegue/15-entornos-github.png) |
| 20 | [#33](https://github.com/MercheLorenzo/MiGaraje/issues/33) | Enlazar CI con CD y verificar el commit y las siete huellas antes de desplegar. | [Ver prueba](evidencias_hito4/exclusiones/README.md) |
| 21 | [#34](https://github.com/MercheLorenzo/MiGaraje/issues/34) | Sustituir contenedores, comprobar salud, medir disponibilidad y ensayar la reversión. | [Ver prueba](evidencias_hito4/rollback/README.md) |
| 22 | [#35](https://github.com/MercheLorenzo/MiGaraje/issues/35) | Bloquear la entrega ante error o diferencias. Demostrar la deriva y su corrección. | [Ver prueba](evidencias_hito4/reconciliacion/README.md) |
| 23 | [#36](https://github.com/MercheLorenzo/MiGaraje/issues/36) | Acreditar ubicación y cifrado. Delimitar las responsabilidades y los riesgos para los datos. | [Ver prueba](evidencias_hito4/primer-despliegue/12-volumenes-cifrados.png) |
| 24 | [#37](https://github.com/MercheLorenzo/MiGaraje/issues/37) | Reunir evidencias de las ejecuciones, revisar la entrega y retirar los recursos temporales. | [Ver prueba](evidencias_hito4/retirada/README.md) |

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

La matriz de CI usa Buildx para publicar cada imagen con la etiqueta `sha-<SHA completo>` y guarda por separado su digest, la huella SHA-256 del contenido publicado. Una etiqueta se puede reasignar. Por eso se exige que GHCR devuelva exactamente la huella producida por esa ejecución de CI. Los siete archivos de huellas se conservan siete días.

El [workflow de CD](../.github/workflows/cd.yml) recibe el evento [workflow_run](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run). La versión procede de `github.event.workflow_run.head_sha`. En dos momentos se contrasta con la punta actual de main para evitar que una ejecución antigua sobrescriba otra más reciente.

| Trabajo | Qué debe probar para dejar pasar al siguiente |
|---|---|
| trust | CD habilitado, repositorio de origen exacto, workflow de CI previsto, evento push, rama main y conclusión success. Comprueba también el SHA descargado. |
| audit | Asume el rol de lectura. Comprueba S3, ejecuta Terraform y verifica la EC2, los dos discos y la ausencia de entradas de red. |
| images | Obtiene los siete archivos del ID de ejecución de CI. Consulta las etiquetas de GHCR y rechaza cualquier ausencia o diferencia. Este trabajo carece de credenciales AWS. |
| deploy | Revalida main, transmite la configuración temporal y envía la orden restringida por SSM. Espera la respuesta de la instancia y comprueba el SHA activo. |

[El programa de GitHub Actions](../deploy/pipeline.py) publica un resumen con los resultados y las referencias verificadas. Solo CI tiene permiso de escritura en paquetes. CD utiliza el [token temporal de GitHub](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) para leerlos. Una ejecución manual de CI en `main` puede publicar imágenes tras superar los controles. El requisito de `push` impide que active un despliegue. Las [pruebas de exclusión](evidencias_hito4/exclusiones/README.md) separan los eventos observados en GitHub de los contextos evaluados localmente.

## 3. Actualización inmutable y recuperación

El [programa de despliegue](../deploy/release.py) alterna dos proyectos Compose, `blue` y `green`, en una sola EC2. Un proyecto sirve la versión activa mientras se inicia el otro. Ambos utilizan el mismo PostgreSQL y redes Docker distintas. El proxy Nginx del host elige el destino del tráfico. El grupo de concurrencia `migaraje-h4-production` de GitHub Actions evita que dos trabajos `deploy` se ejecuten a la vez. La opción `cancel-in-progress: false` permite terminar el despliegue en curso.

### Secuencia de una actualización

**1. Descargar.** La EC2 inicia sesión en GHCR con una configuración temporal en memoria. Descarga las siete imágenes por digest. Si falta una, la actualización acaba antes de sustituir contenedores. El bloqueo local con flock complementa la exclusión mutua de GitHub Actions.

**2. Preparar.** [Compose de producción](../deploy/compose.production.yaml) utiliza las imágenes de Vehicles, Maintenance, Planning, Gateway y Notifications para ejecutar sus cinco migraciones Alembic. Statistics no tiene base propia. Cada servicio espera sus dependencias y el frontend espera al Gateway y a Notifications.

**3. Probar.** La candidata escucha en 127.0.0.1:18081 o 127.0.0.1:28081. La prueba comprueba siete estados healthy, el HTML de MiGaraje, las rutas de salud del Gateway y la denegación de una petición anónima a `/api/auth/me` con HTTP 401.

**4. Cambiar el tráfico.** Se valida Nginx y se recarga la configuración. La cabecera `X-MiGaraje-Release` permite confirmar el color y el commit a través del puerto estable 8081. Solo la versión activa inicia nuevos barridos periódicos de notificaciones.

**5. Confirmar o revertir.** Tras superar las sondas se guardan las referencias de las versiones actual y anterior y se detiene el proyecto antiguo. Un fallo previo al cambio descarta la candidata. Un fallo de validación posterior restaura el destino anterior, repite las sondas y devuelve un error a Actions. En el primer despliegue todavía no existe una versión anterior.

### Límites de la estrategia

La EC2, el proxy y PostgreSQL son puntos únicos de fallo. Las dos versiones necesitan memoria simultáneamente. La reversión cubre los contenedores y el tráfico. Las migraciones ya aplicadas permanecen. Para cambios de esquema se requieren migraciones compatibles con ambas versiones y una copia probada antes de cualquier operación destructiva.

## 4. Auditoría del Reconciler Pattern

Terraform describe el estado deseado. Durante el plan, el proveedor consulta AWS y compara la infraestructura observada con la configuración y el estado remoto. El trabajo de auditoría usa el mismo directorio de Terraform, versión del proveedor, AMI, identificadores y bucket que el aprovisionamiento local.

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

La reconciliación exige una revisión independiente del operador. En la prueba se cambió `DriftDemo` de `terraform-managed` a `manual-h4`. CD bloqueó la entrega antes de verificar las imágenes. El plan de corrección solo modificó la instancia existente. Tras revisarlo y aplicarlo desde la sesión autorizada, el plan volvió a cero. La ruta automatizada de CD no ejecuta `terraform apply`.

**Alcance.** Un plan limpio cubre las propiedades gestionadas por Terraform. La comprobación adicional de las reglas de entrada permite detectar una apertura de red ajena a las reglas declaradas. Las sondas de aplicación se encargan del estado interno de los contenedores.

## 5. Identidad, secretos y permisos

La cuenta utilizada para la práctica no permitió crear el proveedor OIDC de GitHub con las funciones disponibles. Se mantuvo el plan gratuito y se aplicó la alternativa prevista en el [issue #32](https://github.com/MercheLorenzo/MiGaraje/issues/32). La [configuración IAM](../infra/terraform/cd/iam.tf) define dos usuarios técnicos sin consola y dos roles separados. La [captura de configuración](evidencias_hito4/primer-despliegue/15-entornos-github.png) muestra la restricción a `main` y únicamente los nombres de los secretos.

Durante la demostración, cada usuario tenía su propia clave en su entorno de GitHub y carecía de políticas directas. El rol correspondiente confía en ese usuario de la misma cuenta mediante [STS AssumeRole](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html). El workflow solicita sesiones de 15 minutos para auditoría y 35 para despliegue. Los nombres de sesión permiten rastrear la ejecución.

GitHub restringe los dos entornos a `main`. AWS verifica la identidad IAM, pero carece de prueba criptográfica de la rama y del repositorio. Una clave válida expuesta permitiría solicitar sesiones fuera de GitHub. Hay que proteger main, revisar los workflows, retirar ambas claves al terminar y revocar las sesiones si hay indicios de exposición.

| Identidad | Alcance efectivo y límites |
|---|---|
| Operadora local | Crea y retira infraestructura con su sesión temporal. Revisa cambios de red, costes, políticas y acciones de Terraform fuera de CD. |
| migaraje-h4-audit | Lee estado, S3, EC2, usuarios técnicos, roles y documentos de H4. Escribe y elimina solo el bloqueo de S3. |
| migaraje-h4-deploy | Envía únicamente el documento de la entrega al ID de EC2 previsto. Crea y elimina parámetros temporales sin sobrescribirlos. No administra IAM ni lee el estado. |
| migaraje-h4-ssm-role | Gestiona la conexión SSM de la instancia. Se restringe la lectura general de parámetros de la política estándar al prefijo de tránsito de H4. |

El permiso `s3:ListBucket` se concede sobre el bucket compartido. La lectura del contenido mediante `s3:GetObject` se limita al objeto de estado de H4 y a su bloqueo. Esta distinción importa al evaluar el alcance de IAM.

Las operaciones de descripción de EC2 y la [consulta del resultado de SSM](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ssm.html) que exigen recurso global se acotan a Estocolmo. El [documento de SSM](../infra/terraform/cd/ssm.tf) solo admite un identificador de ejecución numérico con guion. Su contenido queda ligado al plan revisado.

### Recorrido de las credenciales

GitHub Environment Secrets es el origen persistente de las tres claves de la aplicación. El runner las envía con un token temporal de GHCR mediante un [SecureString de tránsito](https://docs.aws.amazon.com/systems-manager/latest/userguide/secure-string-parameter-kms-encryption.html) en Estocolmo. La EC2 lo elimina tras leerlo y el runner intenta limpiarlo también al terminar. La orden remota contiene solo el identificador de ejecución.

Los secretos existen durante la ejecución en la memoria y en la configuración privada de los contenedores. Un administrador de Docker puede verlos. Se debe restringir ese acceso y evitar compartir inspecciones completas, estados, trazas, variables o volcados.

## 6. Residencia europea y protección de datos

La [tabla de regiones de AWS](https://docs.aws.amazon.com/global-infrastructure/latest/regions/aws-regions.html) identifica eu-north-1 como Estocolmo, Suecia. El proveedor, el backend y los clientes regionales del despliegue utilizan esa región. CD comprueba la ubicación de S3, la zona de la EC2 y la de sus dos volúmenes cifrados. El estado de Terraform contiene metadatos de infraestructura y se trata por separado de las bases de negocio.

[Ver auditoría de la región](evidencias_hito4/primer-despliegue/01-auditoria.webp) - [Discos, tamaños y cifrado](evidencias_hito4/primer-despliegue/12-volumenes-cifrados.png) - [Grupo sin reglas de entrada](evidencias_hito4/primer-despliegue/13-reglas-entrada.png)

### Reparto de responsabilidades

El [modelo de responsabilidad compartida](https://aws.amazon.com/compliance/shared-responsibility-model/) asigna al proyecto tareas concretas por utilizar EC2.

| Ámbito | AWS | MiGaraje |
|---|---|---|
| Infraestructura | Seguridad física, hardware y capa de virtualización. | Elegir región, limitar la red, actualizar Ubuntu, Docker e imágenes y revisar las políticas IAM. |
| Almacenamiento | Proporcionar EBS, S3 y mecanismos de cifrado. | Habilitar el cifrado, restringir permisos, revisar copias, probar recuperación y borrado. |
| Aplicación | Operar los servicios de identidad y administración contratados. | Validar JWT y roles en el Gateway, aislar usuarios y proteger llamadas internas con clave compartida. |

### Inventario, conservación y límites

| Datos o soporte | Ubicación y control | Conservación y límites |
|---|---|---|
| Cuentas, correo, vehículos, kilometraje, intervenciones, costes, reglas y avisos | Cinco bases PostgreSQL en el EBS cifrado de 20 GiB de `eu-north-1a`. El Gateway comprueba el propietario y el rol. | Los datos persistieron entre cambios de versión. El volumen se eliminó al retirar la instalación. La consulta regional posterior devolvió cero instantáneas propias. |
| Registros de aplicación y sistema | En EC2, los registros pueden incluir identificadores. Docker limita cada contenedor a dos archivos de 5 MB. | La rotación por tamaño limita el volumen, sin fijar una duración en días. Las capturas seleccionadas evitan datos privados de acceso. |
| Estado y bloqueo de Terraform | Bucket privado de S3 en `eu-north-1`, cifrado y con versiones. | Se conserva para posteriores prácticas. Debe revisarse la retención de versiones. El estado describe infraestructura, sin sustituir una copia de PostgreSQL. |
| GitHub Actions y GHCR | Los artefactos de CI contienen las huellas de imágenes. Los trabajos de CD muestran resultados filtrados. | Las huellas de CI se conservan siete días como artefactos. Las imágenes, la documentación y los registros tienen ciclos distintos. GitHub y otros proveedores pueden tratar metadatos fuera de Suecia. |
| Correo y exportaciones | SMTP quedó sin configurar en el despliegue. Las exportaciones se descargan en el dispositivo del usuario. | Un proveedor de correo recibiría direcciones y contenido si se habilitase. Habría que evaluar al encargado y sus posibles transferencias antes de utilizarlo con datos reales. |

Las capturas funcionales muestran únicamente **Usuario Demo Hito 4**, el Toyota Corolla y el cambio de aceite de **90,00 €**. El perfil permite editar el nombre y la aplicación permite corregir y eliminar registros de vehículos y mantenimientos. Una supresión integral exige verificar las relaciones entre servicios, notificaciones, registros y copias. Esa operación completa y una restauración de copias quedan fuera de las pruebas realizadas.

La residencia europea aporta una evidencia concreta. Para utilizar datos personales reales habría que justificar finalidad y base jurídica, informar a los usuarios, atender sus derechos y revisar conservación, encargados, incidentes y transferencias internacionales conforme al [RGPD](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX%3A32016R0679), en especial sus artículos 5, 6, 12 a 22, 25, 28, 32 a 34 y 44 a 49.

## Cierre del laboratorio

En la [retirada documentada](evidencias_hito4/retirada/README.md) se desactivó `H4_ENABLED` y se eliminaron las claves IAM y seis entradas de GitHub Secrets asociadas a AWS. Terraform retiró los 28 recursos previstos. La revisión regional no encontró instancias activas del proyecto, volúmenes EBS, instantáneas propias, direcciones IP elásticas ni parámetros temporales de despliegue. El bucket privado de S3 permanece fuera del plan y sus versiones pueden generar costes. El alcance de la verificación se limita al laboratorio.

Después de la retirada, la [CI del 20 de diciembre](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611698700) terminó en verde y el [CD asociado](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263) omitió los cuatro trabajos. El [detalle de eventos](evidencias_hito4/exclusiones/README.md) distingue este caso de la prueba local con CI fallida.

La [guía de revisión y reproducción](HITO4_GUIA.md) explica cómo evaluar la entrega sin crear recursos y cómo repetir la demostración en un entorno autorizado.
