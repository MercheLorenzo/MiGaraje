# Guía de ejecución del Hito 4 de MiGaraje

Continuación de la [memoria técnica y mapa de issues](HITO4.md). Los comandos de Windows utilizan PowerShell. Todo el recorrido parte de la raíz del repositorio. Antes de crear o eliminar recursos, revisa tu presupuesto y el plan de Terraform.

## 7. Incorporar el ZIP sin perder cambios

Trabaja desde la raíz de tu copia local de MiGaraje en PowerShell. El paquete contiene solo archivos nuevos o modificados sobre la copia del Hito 3. Conserva aparte el ZIP original. Si ya hay trabajo en la rama, revisa las diferencias antes de copiar encima, en especial las de CI y del README.

```powershell
Set-Location C:\Users\ASUS\Documents\MiGaraje
git status --short
git branch --show-current
git fetch origin
git switch feature/hito4-cd
```

Si la rama aún no existe localmente ni en GitHub, créala desde la versión actual de main con `git switch -c feature/hito4-cd origin/main`. Si tiene cambios propios, guárdalos antes de continuar. El ZIP de partida identifica el commit f740081 de main.

### Extraer primero en una carpeta temporal

```powershell
$zip = "$HOME\Downloads\MiGaraje_Hito4_Cambios.zip"
$tmp = Join-Path $env:TEMP ("MiGaraje-" + [guid]::NewGuid())
Expand-Archive -LiteralPath $zip -DestinationPath $tmp
Get-ChildItem $tmp -Force
git diff --no-index -- README.md "$tmp\README.md"
```

Un código 1 en este último comando significa que hay diferencias. El ZIP incluye la carpeta .github. Si la rama contiene una edición posterior de un archivo afectado, integra ese archivo manualmente en lugar de sobrescribirlo. Para una rama limpia basada en el Hito 3 puedes copiar el conjunto completo.

```powershell
Get-ChildItem $tmp -Force | Copy-Item -Destination . -Recurse -Force
git status --short
git diff --stat
git ls-files -- backups .env "*.tfvars" "*.tfplan" "*.tfstate"
```

**Atención al volcado de H3.** El índice del ZIP incluía `backups/migaraje-backup.dump`, descrito como ficticio en la documentación previa. Las nuevas exclusiones de Git previenen altas futuras. Si quieres dejar de versionar esa copia, usa `git rm --cached -- backups/migaraje-backup.dump`. El archivo seguirá en tu equipo y en el historial previo. El paquete de H4 lo excluye.

## 8. Preparar herramientas y validar la rama

Necesitas Git, GitHub CLI, Python 3.12, Terraform 1.17.2, AWS CLI v2, el complemento Session Manager y Docker Desktop con Compose v2 o posterior. Si falta GitHub CLI, instálalo con `winget install --id GitHub.cli -e` y abre otra terminal. Comprueba los programas desde la raíz del proyecto.

```powershell
git --version
gh --version
python --version
terraform version
aws --version
session-manager-plugin
docker compose version
gh auth status
```

Si no tienes sesión en GitHub CLI, ejecuta `gh auth login --web --scopes workflow`, elige GitHub.com y tu cuenta de MercheLorenzo. Revisa que el repositorio de destino sea MercheLorenzo/MiGaraje. La autorización del CLI es local y no se copia al workflow.

### Pruebas que no crean recursos

```powershell
python scripts/test_hito3_structure.py
python scripts/test_hito4.py --compose --terraform
terraform fmt -check -recursive infra/terraform
$tf = "infra/terraform/cd"
terraform "-chdir=$tf" init -backend=false -lockfile=readonly
terraform "-chdir=$tf" validate
```

Deben pasar siete pruebas de H3 y veinte de H4. Si Terraform detecta errores, resuélvelos antes de crear recursos. El modo sin backend no consulta el estado de producción.

### Preparar el pull request

```powershell
git add .gitattributes .gitignore .github/workflows README.md
git add deploy scripts/hito4.py scripts/test_hito4.py
git add infra/terraform/cd infra/terraform/aws/modules/compute
git add frontend/nginx.conf services/notifications-service/app/main.py
git add docs/HITO4.md docs/HITO4_GUIA.md docs/evidencias_hito4
git diff --cached --name-only
git diff --cached --check
```

Comprueba que aparece .terraform.lock.hcl y que quedan fuera .env, volcados, planes, backend.hcl, archivos tfvars y .terraform. No uses `git add -f` para incorporar credenciales o archivos generados.

## 9. GitHub y proveedor de identidad de AWS

Antes de gastar créditos, sube la rama y espera a que pase CI. Abre un pull request de feature/hito4-cd hacia main y mantenlo sin fusionar mientras preparas el laboratorio.

```powershell
git commit -m "feat(cd): desplegar MiGaraje en AWS con auditoría y rollback"
git push -u origin feature/hito4-cd
```

En la descripción puedes escribir `Refs #31, #32, #33, #34, #35, #36, #37`. Guarda el cierre de cada issue para cuando tengas sus evidencias. La rama debe ejecutar las pruebas y omitir la publicación de imágenes.

### Crear los dos entornos de GitHub

**1.** En el [repositorio](https://github.com/MercheLorenzo/MiGaraje), abre Settings, Environments y New environment. Crea exactamente `h4-audit` y `production`. Si ya existen, revisa su configuración antes de cambiar nada.

**2.** En cada entorno elige Deployment branches and tags, Selected branches and tags y Add deployment branch or tag rule. Selecciona Branch, escribe `main` y guarda. Deja una única regla de rama. Evita temporizadores y revisores de entorno para que la entrega posterior a CI sea automática. Protege main mediante un ruleset con pull request y comprobaciones de CI. No exijas CD como condición previa a la fusión.

**3.** En Settings, Actions, General, permite las acciones de GitHub, Docker, HashiCorp, AWS y Hadolint. En los paquetes GHCR ya existentes revisa Package settings y Manage Actions access. MiGaraje necesita publicar desde CI y leer desde CD. Los paquetes pueden seguir privados.

### Crear o reutilizar OIDC una sola vez

En AWS abre IAM, Identity providers. Busca `token.actions.githubusercontent.com`. Si existe, revisa su audiencia. Si falta, pulsa Add provider, OpenID Connect. Introduce `https://token.actions.githubusercontent.com` y la audiencia `sts.amazonaws.com`. Guarda el proveedor. Terraform creará los dos roles. No crees usuarios IAM ni pares SSH para CD.

Conserva desactivada o sin crear la variable de repositorio H4_ENABLED hasta que la EC2 y los secretos estén preparados.

## 10. Recuperar la sesión y comprobar el presupuesto

En AWS revisa el plan, los créditos restantes, la fecha de caducidad, los límites del proyecto y las cuotas de EC2. El laboratorio consume capacidad de cómputo, IPv4 pública, EBS, S3 y tráfico. Comprueba que están permitidos IAM, el proveedor OIDC, SSM Run Command, Parameter Store y el cifrado con la clave administrada de SSM.

### Reutilizar los perfiles del Hito 3

```powershell
aws login --profile migaraje-lab
aws configure set region eu-north-1 --profile migaraje-lab
$proc = 'aws configure export-credentials --profile migaraje-lab --format process'
aws configure set credential_process $proc --profile migaraje-terraform
aws configure set region eu-north-1 --profile migaraje-terraform
$env:AWS_PROFILE = "migaraje-terraform"
$env:AWS_REGION = "eu-north-1"
$env:AWS_DEFAULT_REGION = "eu-north-1"
aws sts get-caller-identity
.\infra\terraform\aws\scripts\preflight-free-plan.ps1 -Profile migaraje-lab
$env:AWS_PROFILE = "migaraje-terraform"
```

El segundo perfil permite al proveedor de AWS 5.x consumir las credenciales temporales del primero. No ejecutes el contenido de $proc como un comando suelto, porque imprimiría credenciales. Oculta el ID de cuenta y el ARN en las capturas.

### Comprobar el backend y fijar Ubuntu

```powershell
Test-Path .\infra\terraform\aws\backend.hcl
python scripts/hito4.py prepare
```

El asistente lee el nombre del bucket local, comprueba propietario, ubicación, versionado, cifrado, acceso público y OIDC. Obtiene los IDs de GitHub, selecciona una AMI oficial de Canonical y genera en `infra/terraform/cd` los archivos ignorados backend.hcl y terraform.tfvars.json. Al repetir conserva la AMI.

Si falta el archivo de H3, confirma el bucket existente en S3 y crea en la ruta indicada un archivo de texto con la línea `bucket = "NOMBRE_REAL"`. Si la cuenta impide estas operaciones, revisa el permiso concreto. Evita cambiar de región o de plan para sortear la restricción.

## 11. Aprovisionar y comprobar la EC2

Ejecuta estos comandos desde la raíz, con la sesión anterior. El directorio cd utiliza una clave S3 propia. Evita reutilizar el plan guardado de H3 o ejecutar apply en el directorio aws.

```powershell
$tf = "infra/terraform/cd"
terraform "-chdir=$tf" init -reconfigure "-backend-config=backend.hcl"
terraform "-chdir=$tf" validate
terraform "-chdir=$tf" plan "-out=h4.tfplan"
```

Revisa lo que se creará y si hay eliminaciones o reemplazos. Confirma la región, los dos discos cifrados, el rol de la instancia, los roles de GitHub y el documento SSM. Si el primer plan incluye recursos ajenos o algo inesperado, detente. El siguiente comando ejecuta el plan guardado directamente y puede consumir créditos.

```powershell
terraform "-chdir=$tf" apply h4.tfplan
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
$id = terraform "-chdir=$tf" output -raw instance_id
aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$id" --query "InstanceInformationList[].PingStatus"
```

El plan posterior debe devolver 0. Espera a que aparezca Online. Si tardara, revisa en EC2 los controles de estado, el perfil IAM de la instancia, las rutas de salida y el agente SSM. Conecta con `aws ssm start-session --target $id`. Dentro del servidor Ubuntu ejecuta los comandos siguientes.

```bash
sudo cloud-init status --wait
sudo tail -n 15 /var/log/migaraje-bootstrap.log
sudo mountpoint /mnt/migaraje-data
sudo docker compose version
sudo test -f /opt/migaraje/ready && echo HOST_READY
exit
```

Antes del primer CD se espera HOST_READY y todavía no hay interfaz de MiGaraje. Si falla el arranque, revisa el registro sin publicar datos privados. No construyas ni arranques la aplicación manualmente en la EC2.

## 12. Configurar Secrets y activar la entrega

El asistente verifica las restricciones de ambos entornos y lee los ARN generados por Terraform. En una instalación nueva, ejecuta desde la raíz el primer comando. Genera tres valores aleatorios independientes de 32 bytes en hexadecimal y los envía por entrada estándar a GitHub CLI. No imprime sus valores.

```powershell
python scripts/hito4.py settings --init-secrets
```

Si ya existen las claves y los datos, usa `python scripts/hito4.py settings` sin la opción de inicialización. El asistente actualiza las referencias AWS y conserva los secretos de aplicación existentes. Nunca generes una nueva contraseña para una base ya inicializada sin coordinar el cambio en PostgreSQL.

| Lugar | Tipo y nombre | Valor o procedencia |
|---|---|---|
| h4-audit | Secret AWS_ROLE_ARN | Salida audit_role de Terraform. |
| h4-audit | Secret TF_BUCKET | Nombre del bucket de estado de H3. |
| h4-audit | Variable H4_AMI | Campo ami del archivo local terraform.tfvars.json. |
| production | Secret AWS_ROLE_ARN | Salida deploy_role de Terraform. |
| production | Secret POSTGRES_PASSWORD | 64 caracteres hexadecimales en minúsculas. |
| production | Secrets JWT_SECRET e INTERNAL_API_KEY | Dos valores distintos, cada uno de 64 caracteres hexadecimales en minúsculas. |
| production | Variable H4_SIMULATE_FAILURE | Ausente o false durante el funcionamiento normal. |

En Settings, Environments, comprueba los nombres, nunca sus valores. Si configuras las entradas manualmente utiliza Environment secrets y Environment variables siguiendo la tabla. El token temporal GITHUB_TOKEN lo genera GitHub en cada trabajo.

**Activación final.** Abre Settings, Secrets and variables, Actions, Variables, New repository variable. Crea `H4_ENABLED` con valor `true`. También puedes ejecutar el comando equivalente.

```powershell
gh variable set H4_ENABLED --body true -R MercheLorenzo/MiGaraje
```

Solo ahora fusiona el pull request hacia main. La fusión debe producir el push que inicia la entrega automática.

## 13. Verificar el primer despliegue y la actualización

En [GitHub Actions](https://github.com/MercheLorenzo/MiGaraje/actions) abre MiGaraje CI para el push a main. Guarda su URL y el SHA completo. Tras las siete publicaciones debe aparecer MiGaraje CD automáticamente. Abre el resumen y comprueba trust, audit, images y deploy. Guarda la URL, el código 0, los siete digests y las líneas HEALTH_OK y DEPLOYED.

### Abrir la aplicación sin publicar puertos

En PowerShell recupera el ID si has cambiado de terminal. Mantén el siguiente túnel abierto. Si el puerto 8081 ya está ocupado, detén el frontend local que usa ese puerto o cambia solo localPortNumber y adapta la URL y el puerto en el monitor.

```powershell
$env:AWS_PROFILE = "migaraje-terraform"
$env:AWS_REGION = "eu-north-1"
$id = terraform -chdir=infra/terraform/cd output -raw instance_id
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

Antes del trabajo deploy inicia `python scripts/hito4.py monitor 300`. Repite la medición si termina antes del cambio. Anota ambos colores, SHA, muestras y errores. Confirma que el vehículo sigue registrado. La sonda se toma aproximadamente cada medio segundo. Cero errores observados no demuestra disponibilidad absoluta.

## 14. Demostrar deriva y reconciliación

Elige una ventana sin despliegues en curso. Usa la sesión local de AWS y recupera el ID de la instancia desde el estado de H4. Cambia exclusivamente la etiqueta de laboratorio. No modifiques reglas de red, claves ni volúmenes.

```powershell
$tf = "infra/terraform/cd"
$id = terraform "-chdir=$tf" output -raw instance_id
aws ec2 create-tags --resources $id --tags Key=DriftDemo,Value=manual-h4
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
```

**Resultado esperado.** Terraform debe proponer restaurar el valor terraform-managed y devolver 2. Para repetir la auditoría automática ve al último CD asociado a la punta actual de main y usa Re-run all jobs. Es importante repetir todos los trabajos de CD. Si el SHA ya no es el actual o han caducado los artefactos, genera un push nuevo mediante un pequeño cambio de documentación con pull request.

Captura el resultado de audit y los trabajos images y deploy omitidos. El frontend debe seguir en la última versión sana. Un cambio dentro de Git también puede producir un 2. Para diferenciarlo de una modificación externa, compara el plan normal con `terraform "-chdir=$tf" plan -refresh-only`. No apliques el plan de solo refresco como corrección.

### Restaurar el valor declarado

```powershell
terraform "-chdir=$tf" plan "-out=reconciliar.tfplan"
terraform "-chdir=$tf" show reconciliar.tfplan
```

Continúa únicamente si el plan contiene la corrección prevista, sin reemplazos ni destrucciones. Un plan guardado se aplica sin pedir una segunda confirmación.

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

Vuelve a ejecutar **todos los trabajos del último CD** originado por un push válido de main, con el mismo SHA y artefactos vigentes. También puedes iniciar una entrega nueva con un cambio inocuo. El programa comprueba una cabecera de versión deliberadamente incorrecta después de conmutar Nginx. Esta sonda debe fallar.

El resultado esperado es un deploy en rojo con ROLLBACK_OK. Comprueba en el túnel que han vuelto el color y SHA anteriores. Si aparece ROLLBACK_FAILED, conserva ambos proyectos y revisa el proxy antes de intentar otra entrega.

### Retirar el fallo y probar la recuperación

```powershell
gh variable set H4_SIMULATE_FAILURE --env production --body false -R $repo
curl.exe -sS -I http://127.0.0.1:8081/
curl.exe -fsS http://127.0.0.1:8081/health/ready
```

Repite CD y registra el resultado sano. La variable debe quedar en false o eliminarse. Para recuperar más tarde una versión antigua, revierte en Git el cambio de aplicación mediante un pull request revisado y deja que CI y CD vuelvan a ejecutarse. Comprueba primero la compatibilidad de las migraciones.

### Demostrar los casos excluidos

Conserva la ejecución de feature y del pull request. Comprueba que no hay publicación ni despliegue. Para un fallo de CI utiliza una rama desechable y una prueba fallida temporal, sin fusionarla. La condición de éxito queda además verificada en el código. No rompas main deliberadamente para obtener una captura.

## 16. Diagnóstico y mantenimiento

Consulta el último paso correcto antes de repetir una entrega. Evita imprimir variables de entorno, planes completos en público, credenciales temporales o el resultado íntegro de docker inspect.

| Síntoma | Qué revisar |
|---|---|
| CD ausente u omitido | Comprueba que cd.yml ya está en la rama predeterminada, que H4_ENABLED vale true y que el evento fue push a main, con CI correcta. Una ejecución manual de CI queda excluida. |
| OIDC o AccessDenied | Comprueba proveedor, audiencia, IDs, rama y entorno. Revisa el ARN del rol y la acción denegada en AWS. Corrige el permiso concreto con Terraform local. |
| Plan con código 1 o 2 | Reproduce el plan local. Comprueba la clave de H4, sesión, bloqueo y AMI. Si cambiaste release.py o los Compose, revisa y aplica la nueva versión del documento SSM. |
| Falta un digest | Revisa la publicación, la retención de siete días y el acceso de Actions a cada paquete. Un nuevo push legítimo reconstruye las evidencias. |
| HOST_NOT_READY o BUSY | Revisa cloud-init y el montaje. Si ya hay una orden ejecutándose, espera antes de reintentar. |
| Fallo tras PULL_OK | Revisa disco, memoria, acceso a PostgreSQL y compatibilidad de migraciones. Nunca reinicialices el directorio de datos para probar. |
| Sin respuesta o reversión fallida | En una sesión SSM comprueba sudo nginx -t, sudo docker ps -a y las sondas de los dos puertos locales. Si el estado y el proxy discrepan, identifica la versión sana antes de recuperar el servicio. |

### Rotación y revocación

Desactiva H4_ENABLED para tareas de mantenimiento. Si una clave se filtra, revoca el acceso afectado y cambia el secreto. Rotar JWT_SECRET invalida sesiones. Rota INTERNAL_API_KEY de forma coherente entre servicios. El cambio de POSTGRES_PASSWORD requiere actualizar también el rol de PostgreSQL en una ventana protegida y verificar la copia de recuperación.

Si se interrumpe el runner, revisa en Parameter Store el prefijo /migaraje/h4/run/. Elimina solo parámetros huérfanos de ejecuciones ya terminadas. El acceso a otras identidades con permisos de lectura de parámetros y descifrado también debe revisarse.

## 17. Evidencias y resultados verificables

### Validación efectuada sobre la copia local

| Comprobación | Resultado y alcance |
|---|---|
| Seis servicios | 111 pruebas pytest superadas. Vehicles 17, Maintenance 30, Planning 50, Gateway 11, Statistics 1 y Notifications 2. Ruff y formato correctos. |
| H3 y H4 | 7 pruebas estructurales y 20 pruebas nuevas superadas. Las de H4 incluyen configuración de ambos Compose, control de versiones, bloqueo, secretos y recuperación simulada. |
| Terraform 1.17.2 | Formato e inicialización sin backend correctos. Terraform local produjo 0 sin cambios, 2 con cambios y 1 con sintaxis inválida en un directorio temporal. |
| Automatización | actionlint validó los workflows. ShellCheck revisó el arranque y la orden SSM renderizados. Las comprobaciones JavaScript y la prueba de estados del frontend pasaron. |

**Límite de la verificación.** El entorno local de revisión bloqueó el canal de comunicación con el proveedor de AWS y carecía de motor Docker. La validación completa del proveedor, los contenedores en ejecución, los permisos reales, el tiempo de interrupción, la deriva en AWS y el resultado de CD requieren las pruebas anteriores. Los tests simulados no sustituyen esas evidencias.

### Cómo guardar las ejecuciones

Copia los números finales de las URL de CI y CD en GitHub Actions. En PowerShell introduce los identificadores numéricos cuando se soliciten.

```powershell
$ci = Read-Host "ID de CI"
$cd = Read-Host "ID de CD"
python scripts/hito4.py evidence $ci $cd
```

El asistente consulta GitHub y escribe un Markdown filtrado en docs/evidencias_hito4. Ejecútalo antes de relanzar el mismo CD para conservar el intento fallido. Si repites un ID, renombra el informe anterior y conserva ambos. Descarta cualquier dato sensible antes de publicar.

Completa el [registro de evidencias](evidencias_hito4/README.md) con los enlaces, capturas saneadas y medidas reales. Una profesora puede inspeccionar los workflows, las huellas, la memoria y las pruebas locales sin acceder a tus secretos ni disponer de una EC2 activa.

## 18. Retirar el laboratorio y cerrar la entrega

Cuando ya tengas las pruebas y no se necesite la EC2 para la evaluación, desactiva el despliegue. Espera a que terminen las ejecuciones de Actions y SSM. Cierra el túnel con Ctrl+C. Confirma que has guardado las evidencias y que los datos son desechables o tienen una copia autorizada y verificada.

```powershell
gh variable set H4_ENABLED --body false -R MercheLorenzo/MiGaraje
$tf = "infra/terraform/cd"
terraform "-chdir=$tf" state list
terraform "-chdir=$tf" plan -destroy "-out=retirada.tfplan"
terraform "-chdir=$tf" show retirada.tfplan
```

**Operación irreversible.** El plan de retirada elimina también el volumen de PostgreSQL y las roles de IAM de H4. Comprueba que no incluye el bucket compartido ni otros recursos ajenos. El siguiente comando aplica el plan sin otra confirmación. Ejecútalo únicamente cuando quieras retirar el laboratorio.

```powershell
terraform "-chdir=$tf" apply retirada.tfplan
terraform "-chdir=$tf" state list
terraform "-chdir=$tf" plan -destroy -detailed-exitcode
$LASTEXITCODE
```

Se espera una lista de estado vacía y un plan de retirada con código 0. Verifica además en AWS la ausencia de EC2 activas y discos H4. Revisa instantáneas, parámetros temporales, IPv4 y facturación. El bucket con versiones y el proveedor OIDC se conservan fuera de ese estado. S3 y las copias retenidas pueden seguir consumiendo créditos.

### Cerrar la documentación

Anota fecha, recursos retirados, resultado observado y qué se conserva. Revisa Secrets y elimina referencias obsoletas de entornos dedicados tras decidir si necesitarás recuperar datos. No borres claves que protejan copias pendientes de restaurar.

En una rama de documentación añade los informes y actualiza el estado de la memoria. Revisa los enlaces, `git status` y `git diff --cached --check`. Con H4_ENABLED desactivado, fusionar las evidencias evita intentar desplegar sobre infraestructura retirada. Cierra los issues de GitHub #31 a #37 únicamente cuando se hayan satisfecho sus criterios.
