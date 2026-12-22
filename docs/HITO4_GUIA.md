# MiGaraje - Guía de revisión y reproducción del Hito 4

[Portada](../README.md) - [Memoria técnica, secciones 1 a 6](HITO4.md) - [Resultados, capturas e informes](evidencias_hito4/README.md)

Esta guía continúa la numeración de la memoria técnica. Elige el recorrido según lo que quieras hacer.

| Objetivo | Recorrido | Acceso necesario |
|---|---|---|
| Usar MiGaraje en tu ordenador | [Instalación y uso de la aplicación](README.md) | Git y Docker Compose. |
| Evaluar la entrega | [Revisión de evidencias](#7-revisar-la-entrega-sin-activar-aws) y [resultados](#17-evidencias-y-resultados-verificables) | Navegador. Las capturas y los informes están en el repositorio. |
| Repetir las pruebas locales | [Comprobaciones sin AWS](#8-pruebas-locales-sin-aws) y [prueba de eventos](evidencias_hito4/exclusiones/README.md) | Herramientas locales, sin secretos de despliegue. |
| Recrear el laboratorio | [Preparación](#9-preparación-opcional-del-entorno-de-demostración), apartados 9 a 16 y [retirada](#18-retirar-el-laboratorio-y-cerrar-la-entrega) | Administración autorizada del repositorio y de la cuenta AWS. Puede generar costes y eliminar datos. |

## 7. Revisar la entrega sin activar AWS

La infraestructura se retiró al completar la demostración. La memoria y las pruebas archivadas permiten evaluar el hito sin abrir una cuenta de AWS ni proporcionar secretos. Los comandos de esta guía utilizan PowerShell desde la raíz de MiGaraje, salvo los bloques Bash que indican expresamente su ejecución en la EC2.

1. Abre el [primer despliegue](evidencias_hito4/primer-despliegue/README.md) y compara el SHA de CI con las siete etiquetas de GHCR y la cabecera de versión.
2. Contrasta los [cinco intentos de la segunda ejecución](evidencias_hito4/README.md#ejecuciones-vinculadas). Los intentos 2 y 4 fallaron de forma deliberada en trabajos distintos.
3. Revisa las [pruebas de eventos excluidos](evidencias_hito4/exclusiones/README.md), las [políticas IAM](../infra/terraform/cd/iam.tf) y la [residencia de los datos](HITO4.md#6-residencia-europea-y-protección-de-datos).
4. Comprueba el [estado final](evidencias_hito4/retirada/README.md). El apartado 8 permite repetir las comprobaciones locales.

La versión de la aplicación que se desplegó en el segundo ensayo corresponde al [commit 3f75198](https://github.com/MercheLorenzo/MiGaraje/commit/3f75198a41a2175ad18cef58a282764111907814). Las evidencias y la portada se completaron en commits posteriores. Para revisar el conjunto utiliza la versión publicada de la documentación.

## 8. Pruebas locales sin AWS

Con Python 3.11 o 3.12, Terraform 1.17.2 y Docker Compose v2 o posterior, ejecuta desde la raíz del proyecto los comandos siguientes.

```powershell
python -X utf8 scripts/test_hito3_structure.py
python -X utf8 scripts/test_hito4.py --compose --terraform
terraform fmt -check -recursive infra/terraform
```

Se esperan siete pruebas estructurales de H3 y veinticuatro de H4. Las pruebas validan los archivos de Compose y utilizan un recurso integrado de Terraform en una carpeta temporal para comprobar los códigos `0`, `2` y `1`. No consultan el estado remoto. Para repetir la validación del proveedor en una copia limpia se necesita, además, poder descargar e iniciar el proveedor fijado en el archivo de bloqueo.

```powershell
$tf = "infra/terraform/cd"
terraform "-chdir=$tf" init -backend=false -lockfile=readonly
terraform "-chdir=$tf" validate
```

La [ejecución de referencia en GitHub Actions](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604037) incluye estos controles. Aquí termina la revisión sin AWS.

## 9. Preparación opcional del entorno de demostración

> Los apartados 9 a 16 y 18 describen operaciones reservadas a quien administra el laboratorio. Requieren permisos y pueden consumir créditos o borrar datos. Con el laboratorio retirado se debe mantener `H4_ENABLED=false`. Los nombres de la cuenta y del repositorio forman parte de las comprobaciones del código. Una copia en otro repositorio requeriría adaptar las restricciones de origen y revisar los permisos antes de usarla.

Para repetir la demostración desde `main` se necesitan Git, GitHub CLI, AWS CLI v2, el complemento Session Manager y acceso autorizado al proyecto y al backend S3. Comprueba localmente las herramientas y la sesión antes de continuar.

```powershell
git status --short --branch
gh auth status
aws --version
session-manager-plugin --version
gh variable get H4_ENABLED -R MercheLorenzo/MiGaraje
```

El código de CD ya está integrado. La reproducción utiliza un nuevo cambio revisado en la rama principal después de preparar el entorno.

### Crear los dos entornos de GitHub

**1.** En el [repositorio](https://github.com/MercheLorenzo/MiGaraje), abre Settings, Environments y New environment. Crea exactamente `h4-audit` y `production`. Si ya existen, revisa su configuración antes de cambiar nada.

**2.** En cada entorno elige Deployment branches and tags, Selected branches and tags y Add deployment branch or tag rule. Selecciona Branch, escribe `main` y guarda. Deja una única regla de rama. Evita temporizadores y revisores de entorno para que la entrega posterior a CI sea automática. Protege main mediante un ruleset con pull request y comprobaciones de CI. No exijas CD como condición previa a la fusión.

**3.** En Settings, Actions, General, permite las acciones de GitHub, Docker, HashiCorp, AWS y Hadolint. En los paquetes GHCR ya existentes revisa Package settings y Manage Actions access. MiGaraje necesita publicar desde CI y leer desde CD. Los paquetes pueden seguir privados.

### Verificar las ramas admitidas

```powershell
python -X utf8 -c "from scripts.hito4 import check_environments; check_environments()"
```

La comprobación debe indicar que ambos entornos están limitados a `main`. Los usuarios y roles del laboratorio los crea Terraform en el apartado 11. El [apartado de identidad de la memoria](HITO4.md#5-identidad-secretos-y-permisos) explica la alternativa utilizada al no disponer de OIDC en esta cuenta.

## 10. Recuperar la sesión y comprobar el presupuesto

En la consola de facturación de AWS, comprueba el plan, los créditos disponibles y su fecha de caducidad. Revisa las cuotas de EC2 y las [condiciones de la capa gratuita](https://aws.amazon.com/free/free-tier-faqs/). El uso de EC2, IPv4, EBS, S3 y tráfico puede consumir créditos o generar costes. Si un servicio necesario exige cambiar de plan, detente y revisa la operación denegada.

### Reutilizar los perfiles del Hito 3

```powershell
aws login --profile migaraje-lab
$env:AWS_PROFILE = "migaraje-terraform"
$env:AWS_REGION = "eu-north-1"
$env:AWS_DEFAULT_REGION = "eu-north-1"
aws sts get-caller-identity --query Account --output text | Out-Null
$LASTEXITCODE
```

El perfil `migaraje-terraform`, configurado en la [guía del Hito 3](../infra/terraform/aws/README.md), utiliza la sesión de `migaraje-lab`. El código esperado es 0. Si falla, revisa el proyecto seleccionado y la configuración del segundo perfil en la guía del Hito 3. Evita imprimir las credenciales temporales.

### Comprobar el backend y fijar Ubuntu

```powershell
Test-Path .\infra\terraform\aws\backend.hcl
python -X utf8 scripts/hito4.py prepare
```

El asistente lee el nombre del bucket local y comprueba su propietario, región, versionado, cifrado y acceso público. Verifica los entornos y consulta la elegibilidad y la oferta de m7i-flex.large en eu-north-1a. La oferta en catálogo no garantiza capacidad, permiso de creación ni coste cero. Genera backend.hcl y terraform.tfvars.json en infra/terraform/cd y conserva la AMI al repetir. Solo consulta servicios remotos y escribe archivos locales ignorados por Git.

Si falta el archivo de H3, confirma el bucket existente en S3 y crea en la ruta indicada un archivo de texto con la línea `bucket = "NOMBRE_REAL"`. Si la cuenta impide estas operaciones, revisa el permiso concreto. Evita cambiar de región o de plan para sortear la restricción.

## 11. Aprovisionar y comprobar la EC2

Ejecuta estos comandos desde la raíz, con la sesión anterior. El directorio cd utiliza una clave S3 propia. Evita reutilizar el plan guardado de H3 o ejecutar apply en el directorio aws.

```powershell
$tf = "infra/terraform/cd"
terraform "-chdir=$tf" init -reconfigure "-backend-config=backend.hcl"
terraform "-chdir=$tf" validate
terraform "-chdir=$tf" plan "-out=h4.tfplan"
```

Revisa lo que se creará y si hay eliminaciones o reemplazos. Confirma la región, los dos discos cifrados, el rol de la instancia, los dos usuarios y roles de GitHub y el documento SSM. Con el estado de H4 vacío y esta configuración, el primer plan debe proponer solo altas. La referencia del laboratorio es `28 to add, 0 to change, 0 to destroy`. El plan sin cambios se espera después de aplicar el de creación. Si el plan incluye recursos ajenos o algo inesperado, detente. El siguiente comando ejecuta el plan guardado directamente y puede consumir créditos.

```powershell
terraform "-chdir=$tf" apply h4.tfplan
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
$id = terraform "-chdir=$tf" output -raw instance_id
aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$id" --query "InstanceInformationList[].PingStatus"
```

Tras una aplicación correcta, el nuevo plan debe devolver `0`. Espera a que la consulta de SSM indique `Online`. Si tardara, revisa en EC2 los controles de estado, el perfil IAM de la instancia, las rutas de salida y el agente SSM. Conecta con `aws ssm start-session --target $id`. Dentro del servidor Ubuntu ejecuta los comandos siguientes.

```bash
sudo cloud-init status --wait
sudo tail -n 15 /var/log/migaraje-bootstrap.log
sudo mountpoint /mnt/migaraje-data
sudo docker compose version
sudo test -f /opt/migaraje/ready && echo HOST_READY
exit
```

Antes del primer CD se espera HOST_READY y todavía no hay interfaz de MiGaraje. Si falla el arranque, revisa el registro sin publicar datos privados. No construyas ni arranques la aplicación manualmente en la EC2.

## 12. Configurar las credenciales de los dos entornos

### Crear las dos claves después de comprobar la EC2

Mantén H4_ENABLED desactivado. Abre IAM, Usuarios de IAM en el proyecto correcto y, en otra pestaña, Settings, Environments del repositorio. Usa las [claves de acceso de IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-keys-admin-managed.html) solo para estos usuarios técnicos.

**1.** Abre `migaraje-h4-audit-ci` y entra en Credenciales de seguridad, Claves de acceso, Crear clave. Elige el caso de uso de un servicio externo y deja vacía la descripción opcional. AWS puede añadirla como etiqueta y producir deriva.

**2.** En GitHub entra en `h4-audit`. Pulsa Add environment secret. Guarda el identificador como `AWS_ACCESS_KEY_ID` y la clave secreta como `AWS_SECRET_ACCESS_KEY`, cada uno por separado. Evita el CSV, el historial del portapapeles, capturas y mensajes. Cierra el asistente de AWS una vez guardados ambos valores.

**3.** Repite con `migaraje-h4-deploy-ci` y el entorno `production`. Usa los mismos nombres con un par diferente. Si se bloquea la creación de claves, detente, retira las claves parciales y revisa la retirada de recursos del apartado 18.

**4.** Para una base recién creada ejecuta el comando siguiente. El asistente revisa usuarios, etiquetas, roles, número de claves activas y nombres de secretos. Solo la ejecución real acredita que los valores funcionan. Genera las tres claves de aplicación ausentes y conserva las existentes.

```powershell
python -X utf8 scripts/hito4.py settings --init-secrets
```

Con datos existentes ejecuta `settings` sin `--init-secrets`. Si falta la contraseña de una base inicializada, recupera su secreto antes de continuar.

### Configuración adicional

| Lugar | Tipo y nombre | Valor o procedencia |
|---|---|---|
| h4-audit | Secret AWS_ROLE_ARN | Salida audit_role de Terraform. |
| h4-audit | Secret TF_BUCKET | Nombre del bucket de estado de H3. |
| h4-audit | Variable H4_AMI | Campo ami del archivo local terraform.tfvars.json. |
| production | Secret AWS_ROLE_ARN | Salida deploy_role de Terraform. |
| production | Secret POSTGRES_PASSWORD | 64 caracteres hexadecimales en minúsculas. |
| production | Secrets JWT_SECRET e INTERNAL_API_KEY | Dos valores distintos, cada uno de 64 caracteres hexadecimales en minúsculas. |
| production | Variable H4_SIMULATE_FAILURE | Ausente o false durante el funcionamiento normal. |

Comprueba los nombres en cada entorno. GitHub genera GITHUB_TOKEN por trabajo. Cada entorno tendrá también los dos secretos de la clave IAM que has creado.

## 13. Activar CD y verificar el primer despliegue

En `production` comprueba que `H4_SIMULATE_FAILURE` esté ausente o valga `false`. Activa CD solo en una nueva demostración y una vez revisados los recursos y permisos anteriores.

```powershell
gh variable set H4_ENABLED --body true -R MercheLorenzo/MiGaraje
```

Con el laboratorio ya preparado, fusiona un cambio revisado hacia `main`. La fusión produce el `push` que inicia CI y, si tiene éxito, CD. Una ejecución manual de CI puede publicar en `main`, pero queda excluida del despliegue.

En [GitHub Actions](https://github.com/MercheLorenzo/MiGaraje/actions) abre MiGaraje CI para el push a main. Guarda su URL y el SHA completo. Tras las siete publicaciones debe aparecer MiGaraje CD automáticamente. Abre el resumen y comprueba trust, audit, images y deploy. Guarda la URL, el código 0, los siete digests y las líneas HEALTH_OK y DEPLOYED.

### Abrir la aplicación sin publicar puertos

En PowerShell recupera el ID si has cambiado de terminal. Mantén el siguiente túnel abierto. Si el puerto 8081 ya está ocupado, detén el frontend local que usa ese puerto antes de abrir el túnel. El monitor utiliza el puerto local 8081.

```powershell
$env:AWS_PROFILE = "migaraje-terraform"
$env:AWS_REGION = "eu-north-1"
$id = terraform "-chdir=infra/terraform/cd" output -raw instance_id
aws ssm start-session --target $id --document-name AWS-StartPortForwardingSession --parameters "portNumber=8081,localPortNumber=8081"
```

En otra terminal, desde la raíz, ejecuta las sondas. Luego entra en http://localhost:8081 y registra un usuario de prueba con datos ficticios. Guarda un vehículo ficticio para comprobar la persistencia tras la actualización.

```powershell
curl.exe -sS -I http://127.0.0.1:8081/
curl.exe -fsS http://127.0.0.1:8081/health/live
curl.exe -fsS http://127.0.0.1:8081/health/ready
curl.exe -i http://127.0.0.1:8081/api/auth/me
```

Se esperan una página con cabecera de versión, dos respuestas de salud correctas y un 401 sin token. Para demostrar la actualización, sincroniza main y crea una nueva rama desde ella. Cambia una frase visible del frontend, abre un pull request y fusiónalo tras superar CI.

Antes de integrar la actualización inicia `python -X utf8 -u scripts/hito4.py monitor 600` en otra terminal. Repite la medición si termina antes del cambio. Anota ambos colores, SHA, muestras y errores. Confirma que el vehículo sigue registrado. La sonda se toma aproximadamente cada medio segundo. Cero errores observados no demuestra disponibilidad absoluta.

## 14. Demostrar deriva y reconciliación

Elige una ventana sin despliegues en curso. Usa la sesión local de AWS y recupera el ID de la instancia desde el estado de H4. Cambia exclusivamente la etiqueta de laboratorio. No modifiques reglas de red, claves ni volúmenes.

```powershell
$tf = "infra/terraform/cd"
$id = terraform "-chdir=$tf" output -raw instance_id
aws ec2 create-tags --resources $id --tags Key=DriftDemo,Value=manual-h4
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
```

**Resultado esperado.** Terraform debe proponer restaurar `terraform-managed` y devolver `2`. Para repetir la auditoría automática ve al último CD asociado a la punta actual de main y usa Re-run all jobs. Es importante repetir todos los trabajos de CD. Si el SHA ya no es el actual o han caducado los artefactos, genera un push nuevo mediante un pequeño cambio de documentación con pull request.

Captura el resultado de audit y los trabajos images y deploy omitidos. El frontend debe seguir en la última versión sana. Un cambio dentro de Git también puede producir un 2. Para diferenciarlo de una modificación externa, compara el plan normal con `terraform "-chdir=$tf" plan -refresh-only`. No apliques el plan de solo refresco como corrección.

### Restaurar el valor declarado

```powershell
terraform "-chdir=$tf" plan -detailed-exitcode "-out=reconciliar.tfplan"
$codigoPlan = $LASTEXITCODE
if ($codigoPlan -eq 2) { terraform "-chdir=$tf" show reconciliar.tfplan }
```

Continúa únicamente si `$codigoPlan` vale `2` y el plan contiene solo la corrección prevista, sin reemplazos ni destrucciones. Un código `0` indica que no hay cambios que aplicar. Ante un error, descarta el plan y revisa la causa. Un plan guardado se aplica sin pedir una segunda confirmación.

```powershell
terraform "-chdir=$tf" apply reconciliar.tfplan
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
```

Guarda el nuevo 0. Repite todos los trabajos de CD y comprueba que la entrega vuelve a permitirse. Para demostrar el código 1 sin afectar a AWS, utiliza el ensayo local de Terraform del apartado 17. El error se provoca en una carpeta temporal con una configuración inválida.

## 15. Ensayar una reversión controlada

Haz esta prueba únicamente con una versión sana y datos ficticios. Anota la cabecera X-MiGaraje-Release y comprueba que la cuenta de prueba funciona. No cambies el esquema de datos durante este experimento.

### Provocar un fallo después de la conmutación

En Settings, Environments, production, Environment variables, crea H4_SIMULATE_FAILURE con valor true. El equivalente en PowerShell es el siguiente.

```powershell
$repo = "MercheLorenzo/MiGaraje"
gh variable set H4_SIMULATE_FAILURE --env production --body true -R $repo
```

Con el túnel SSM abierto, inicia la medición en otra terminal **antes** de repetir el despliegue.

```powershell
python -X utf8 -u scripts/hito4.py monitor 420
```

Mientras el monitor está activo, vuelve a ejecutar **todos los trabajos del último CD** originado por un `push` válido de `main`, con el mismo SHA y artefactos vigentes. El programa de despliegue comprueba una cabecera de versión deliberadamente incorrecta después de conmutar Nginx. Esta sonda debe fallar.

El resultado esperado es un deploy en rojo con ROLLBACK_OK. Comprueba en el túnel que han vuelto el color y SHA anteriores. Si aparece `ROLLBACK_FAILED`, desactiva la simulación, conserva ambos proyectos y revisa el proxy antes de intentar otra entrega.

### Retirar el fallo y probar la recuperación

```powershell
gh variable set H4_SIMULATE_FAILURE --env production --body false -R $repo
curl.exe -sS -I http://127.0.0.1:8081/
curl.exe -fsS http://127.0.0.1:8081/health/ready
```

Cuando hayas confirmado que la versión anterior responde correctamente, repite CD y registra el resultado de la recuperación. La variable debe quedar en false o eliminarse. Para recuperar más tarde una versión antigua, revierte en Git el cambio de aplicación mediante un pull request revisado y deja que CI y CD vuelvan a ejecutarse. Comprueba primero la compatibilidad de las migraciones.

### Demostrar los casos excluidos

Conserva la ejecución de feature y del pull request. Comprueba que no hay publicación ni despliegue. El [ensayo local de eventos](evidencias_hito4/exclusiones/README.md) mantiene la rama principal y las demás condiciones válidas mientras cambia el resultado de CI. Así se puede aislar la condición de éxito sin modificar el workflow. Una CI fallida en una rama de pruebas quedaría excluida también por la rama.

## 16. Diagnóstico y mantenimiento

Consulta el último paso correcto antes de repetir una entrega. Evita imprimir variables de entorno, planes completos en público, credenciales temporales o el resultado íntegro de docker inspect.

| Síntoma | Qué revisar |
|---|---|
| CD ausente u omitido | Comprueba que cd.yml ya está en la rama predeterminada, que H4_ENABLED vale true y que el evento fue push a main, con CI correcta. Una ejecución manual de CI queda excluida. |
| AccessDenied | Revisa la acción denegada, el usuario, el rol, el entorno y la sesión. Si el plan bloquea una acción, detente. Evita ampliar permisos a administrador. |
| Plan con código 1 o 2 | Reproduce el plan local. Comprueba la clave de H4, sesión, bloqueo y AMI. Si cambiaste release.py o los Compose, revisa y aplica la nueva versión del documento SSM. |
| Falta un digest | Revisa la publicación, la retención de siete días y el acceso de Actions a cada paquete. Un nuevo push legítimo reconstruye las evidencias. |
| HOST_NOT_READY o BUSY | Revisa cloud-init y el montaje. Si ya hay una orden ejecutándose, espera antes de reintentar. |
| Fallo tras PULL_OK | Revisa disco, memoria, acceso a PostgreSQL y compatibilidad de migraciones. Nunca reinicialices el directorio de datos para probar. |
| Sin respuesta o reversión fallida | En una sesión SSM comprueba sudo nginx -t, sudo docker ps -a y las sondas de los dos puertos locales. Si el estado y el proxy discrepan, identifica la versión sana antes de recuperar el servicio. |

### Rotación y revocación

Para rotar claves, desactiva H4_ENABLED y espera a que terminen los trabajos. Crea un segundo par para el mismo usuario, sustituye ambos secretos en su entorno y retira la clave anterior en IAM. Repite settings y comprueba el siguiente CD. Ante una filtración, desactiva la clave inmediatamente y revoca las sesiones del rol afectado. Rotar JWT_SECRET invalida sesiones. Rota INTERNAL_API_KEY de forma coherente entre servicios. El cambio de POSTGRES_PASSWORD requiere actualizar también el rol de PostgreSQL en una ventana protegida y verificar la copia de recuperación.

Si se interrumpe el runner, revisa en Parameter Store el prefijo /migaraje/h4/run/. Elimina solo parámetros huérfanos de ejecuciones ya terminadas. El acceso a otras identidades con permisos de lectura de parámetros y descifrado también debe revisarse.

## 17. Evidencias y resultados verificables

### Resultados locales de la versión de referencia

| Comprobación | Resultado y alcance |
|---|---|
| Seis servicios | 111 pruebas pytest superadas. Vehicles 17, Maintenance 30, Planning 50, Gateway 11, Statistics 1 y Notifications 2. Ruff y formato correctos. |
| H3 y H4 | 7 pruebas estructurales y 24 pruebas de H4 superadas. Incluyen Compose, separación de identidades, secretos, elegibilidad simulada, bloqueo y recuperación. |
| Terraform 1.17.2 | Formato e inicialización sin backend correctos. Terraform local produjo 0 sin cambios, 2 con cambios y 1 con sintaxis inválida en un directorio temporal. |
| Automatización | actionlint validó los workflows. ShellCheck revisó el arranque y la orden SSM renderizados. Las comprobaciones JavaScript y la prueba de estados del frontend pasaron. |

### Resultados del entorno de demostración

El [trabajo de H4 en CI](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604037) completó la validación de Terraform con el proveedor AWS y el [trabajo de integración](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604584) arrancó el entorno desechable con PostgreSQL. Los [resultados del laboratorio](evidencias_hito4/README.md) documentan la verificación de identidad, S3, EC2, EBS, conmutación, deriva, reversión y recuperación. Los [once casos de eventos](evidencias_hito4/exclusiones/resultado.txt) se comprobaron de forma local y separada.

Para repetir el caso de código `1` basta con ejecutar las pruebas de H4 del apartado 8 con `--terraform`. El ensayo utiliza una configuración inválida en una carpeta temporal.

### Cómo guardar las ejecuciones

Usa el número que va justo después de `/actions/runs/` en cada enlace de GitHub Actions. En una URL terminada en `/runs/50159538075/attempts/4`, el identificador de CD es `50159538075` y el número de intento es `4`. Introduce los dos identificadores de ejecución que solicita PowerShell.

```powershell
$ci = Read-Host "ID de CI"
$cd = Read-Host "ID de CD"
python -X utf8 scripts/hito4.py evidence $ci $cd
```

El asistente consulta GitHub y escribe un Markdown filtrado en docs/evidencias_hito4. Ejecútalo antes de relanzar el mismo CD para conservar el intento fallido. Si repites un ID, renombra el informe anterior y conserva ambos. El asistente evita sobrescribir un informe existente. Al revisar esta entrega utiliza los archivos publicados, sin volver a generar los informes históricos. Descarta cualquier dato sensible antes de publicar.

El [registro de evidencias](evidencias_hito4/README.md) distingue intentos mediante la ruta `/attempts/N`. El campo `created_at` del workflow se comparte entre reintentos. Para situar cada uno en el tiempo consulta el comienzo y fin de sus trabajos. Los informes publicados identifican cada intento y sus trabajos concretos.

## 18. Retirar el laboratorio y cerrar la entrega

Cuando ya tengas las pruebas y no se necesite la EC2 para la evaluación, desactiva el despliegue. Espera a que terminen las ejecuciones de Actions y SSM. Cierra el túnel con Ctrl+C. Confirma que has guardado las evidencias y que los datos son desechables o tienen una copia autorizada y verificada.

```powershell
gh variable set H4_ENABLED --body false -R MercheLorenzo/MiGaraje
gh variable get H4_ENABLED -R MercheLorenzo/MiGaraje
```

**Revocar las claves antes de destruir.** En IAM, abre Credenciales de seguridad de cada usuario técnico de H4. Desactiva y elimina sus claves de acceso. Retira también AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_ROLE_ARN de cada entorno de GitHub. La eliminación de secretos de GitHub por sí sola deja activas las claves en AWS. Terraform usa force_destroy = false para evitar eliminar usuarios que conserven claves.

```powershell
$tf = "infra/terraform/cd"
terraform "-chdir=$tf" state list
terraform "-chdir=$tf" plan -destroy "-out=retirada.tfplan"
terraform "-chdir=$tf" show retirada.tfplan
```

**Operación irreversible.** El plan de retirada elimina también el volumen de PostgreSQL y los usuarios y roles IAM de H4. Comprueba que no incluye el bucket compartido ni otros recursos ajenos. El siguiente comando aplica el plan sin otra confirmación. Ejecútalo únicamente cuando quieras retirar el laboratorio.

```powershell
terraform "-chdir=$tf" apply retirada.tfplan
terraform "-chdir=$tf" state list
terraform "-chdir=$tf" plan -destroy -detailed-exitcode
$LASTEXITCODE
```

Se espera una lista de estado vacía y un plan de retirada con código 0. Verifica además en AWS la ausencia de EC2 activas y discos H4. Revisa instantáneas, parámetros temporales, IPv4 y facturación. El bucket compartido queda fuera de ese estado. S3 y las copias retenidas pueden seguir consumiendo créditos.

### Estado observado en la práctica

Se retiraron 28 recursos y el plan posterior no encontró objetos pendientes. En la [siguiente ejecución de CD en `main`](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263) los cuatro trabajos quedaron omitidos. Las consultas de AWS devolvieron cero instancias del laboratorio sin terminar, cero volúmenes EBS, cero instantáneas propias y cero direcciones IP elásticas en la región. El prefijo temporal de SSM quedó vacío. Se conservó S3 para el estado remoto. [Consultar capturas y resultados](evidencias_hito4/retirada/README.md).
