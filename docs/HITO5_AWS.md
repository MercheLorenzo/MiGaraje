# MiGaraje · Hito 5 en AWS

Guía de la autora para [#44, acceso público y operación](https://github.com/MercheLorenzo/MiGaraje/issues/44) y [#45, carga y resiliencia](https://github.com/MercheLorenzo/MiGaraje/issues/45). Parte de la infraestructura retirada del [Hito 4](HITO4_GUIA.md) y de las [pruebas locales](HITO5_OBSERVABILIDAD_K6.md). Los comandos de PowerShell 5.1 se ejecutan **uno a uno desde la raíz**. Los bloques Bash son para la EC2 por Session Manager.

> **Decide cuándo debe estar disponible la web antes de crear la EC2.** El requisito de #44 es mantener la URL pública durante toda la evaluación. Si la profesora va a probarla en otra fecha, acuerda la franja, despliega para esa fecha o presupuesta todo el intervalo. Una captura acredita una prueba puntual. Tras la retirada desaparecen la URL y los datos. La defensa puede tener una segunda ventana con otra dirección.

## 0. Tiempo y coste

| Momento | Tarea | Reserva orientativa |
|---|---|---:|
| Antes de AWS | Copiar los cambios, probar, subir la rama y esperar los checks de la PR | 30–60 min |
| Sin EC2 | Cuenta, saldo, sesión, S3, permisos y plan | 10–20 min |
| Con EC2 | Crear recursos, esperar a Ubuntu y activar las reglas | 10–20 min |
| Con EC2 | Claves, merge, CI, CD y comprobación | 15–30 min |
| Con EC2 | Certificado, demo y comprobación externa | 10–20 min |
| Con EC2 | Medición, recogida, capturas y revisión | 15–25 min |
| Fin de la evaluación | Retirada y comprobación del estado | 10–20 min |

Para la primera vez reserva **2–3 horas seguidas** con la preparación local ya hecha. Los tiempos dependen de permisos, capacidad, colas y descarga de imágenes. La ventana durante la cual debe seguir accesible se añade aparte. La primera orden que crea infraestructura es el **apply del paso 4**. El tiempo de cómputo empieza al arrancar EC2, antes de que haya contenedores.

1. Abre la consola de AWS. Comprueba en Inicio y en Billing and Cost Management el plan, los créditos restantes, los días disponibles y la fecha de caducidad. Comprueba que cubran también la defensa. Si se agotan antes, resuelve el acceso con la profesora con antelación.
2. En la [calculadora de AWS](https://calculator.aws/) calcula para Estocolmo una EC2 Linux bajo demanda `m7i-flex.large`, una IPv4 pública, discos gp3 de 24 y 20 GiB, almacenamiento del estado y transferencia. Comprueba el tipo de discos en el plan. Reserva margen para una repetición y para la defensa. La elegibilidad del catálogo no asegura coste cero.
3. Anota en privado el límite que puedes gastar y la hora límite. Usa avisos de presupuesto si están disponibles y una alarma local con 30 min de margen para retirar. Las alertas pueden demorarse. Si falta tiempo, saldo o autorización, aplaza el ensayo. Ningún comando de carga destruye automáticamente recursos.
4. Si necesitas la app abierta varios días, calcula esas horas y programa revisiones de HTTPS, saldo, salud y renovación. S3 y sus versiones se mantienen entre prácticas y pueden tener un coste residual. No se reserva una Elastic IP ni se añade un balanceador, NAT Gateway o plataforma de métricas de pago.

## 1. Preparar la rama sin activar AWS

Tras copiar en el repositorio las rutas del ZIP, comprueba los ficheros ocultos, incluidos `.github` y `.gitignore`. Antes de copiar, conserva cualquier edición propia y verifica que la base es el commit `036d5e7612fbe8e2c5bf383c6456304d449c34c0` o compara los archivos si la rama ya avanzó.

```powershell
Set-Location C:\Users\ASUS\Documents\MiGaraje
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$repo = "MercheLorenzo/MiGaraje"
$rama = "feature/hito5-aws-performance"
$tf = "infra/terraform/cd"
git branch --show-current
git status --short
git diff --check
gh auth status
gh variable get H4_ENABLED -R $repo
python --version
terraform version
aws --version
session-manager-plugin --version
docker compose version
docker pull grafana/k6:2.4.0
docker run --rm grafana/k6:2.4.0 version
```

Deben aparecer la rama prevista y `false`. Si quedaba CD activo, comprueba que no hay una operación en curso y desactívalo. Usa Python 3.11 o superior, Terraform 1.17.2 como en Actions, Docker Desktop Linux, AWS CLI v2 y GitHub CLI. El aviso del Git antiguo sobre caché de tokens no impidió crear la rama. Actualiza Git para Windows en una sesión aparte.

```powershell
gh variable set H4_ENABLED --body false -R $repo
gh variable set H5_PUBLIC --body false -R $repo
terraform fmt -check -recursive infra/terraform
python -X utf8 scripts/test_hito3_structure.py
python -X utf8 scripts/test_hito4.py --compose --terraform
python -X utf8 scripts/test_hito5.py
python -X utf8 scripts/hito5.py --help
```

Se esperan 7, 24 y 10 pruebas respectivamente. En PowerShell comprueba `$LASTEXITCODE` inmediatamente después de cada orden externa si hay dudas. Salvo los códigos detallados explicados más abajo, sigue solo con 0. Los tests del proyecto usan configuración local y simulaciones. La validación del proveedor AWS se realiza también en Actions y en el paso 3.

```powershell
git add -- .github/workflows/ci.yml .github/workflows/cd.yml .gitignore
git add -- deploy/pipeline.py deploy/hito5_host.py infra/terraform/cd/hito5.tf
git add -- scripts/hito5.py scripts/h5_report.py scripts/test_hito5.py
git add -- tests/load/migaraje.js docs/HITO5_AWS.md
git diff --cached --stat
git diff --cached --check
```

Revisa los 11 archivos antes del commit. Si aparece algo adicional, identifícalo antes de seguir. Los comandos no requieren subir `.env`, credenciales, planes, el ZIP ni la carpeta `.h5-local`.

```powershell
git commit -m "feat: acceso HTTPS en AWS y medicion de rendimiento con k6 (#44, #45)"
git push origin $rama
gh pr create -R $repo --base main --head $rama --title "Hito 5 · HTTPS y rendimiento en AWS" --body "Refs #44, refs #45. La evidencia real se incorporara tras la ejecucion en AWS."
gh pr checks $rama -R $repo --watch
git status --short
```

Espera a que estén en verde las pruebas obligatorias y la validación Terraform. Si ya hay PR usa esa misma. **Deja la PR abierta hasta el paso 7**. Así la integración en main disparará el despliegue cuando esté lista la infraestructura. Puedes parar aquí sin tener EC2.

## 2. Iniciar sesión y recuperar el estado existente

Usa una sola PowerShell. Si has cambiado de terminal, repite el bloque de variables antes de nada. La sesión debe ser de tu cuenta de prácticas. Usa la región Europa (Estocolmo) también en la consola.

```powershell
Set-Location C:\Users\ASUS\Documents\MiGaraje
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$repo = "MercheLorenzo/MiGaraje"
$rama = "feature/hito5-aws-performance"
$tf = "infra/terraform/cd"
$env:AWS_REGION = "eu-north-1"
$env:AWS_DEFAULT_REGION = "eu-north-1"
$env:AWS_PAGER = ""
aws login --profile migaraje-lab
$env:AWS_PROFILE = "migaraje-terraform"
aws sts get-caller-identity --query Account --output text
gh variable get H4_ENABLED -R $repo
git fetch origin
git status -sb
git log --oneline HEAD..origin/main
Test-Path .\infra\terraform\aws\backend.hcl
```

Compara la cuenta en privado. Debe ser la de H4. Espera `false`, rama limpia y sincronizada, sin novedades de main pendientes y `True` en la última orden. Si cambió main, integra y vuelve a comprobar la PR antes de aprovisionar. Si falta el perfil, recupera la configuración de [Hito 3](../infra/terraform/aws/README.md). Si falta el archivo, localiza en S3 el bucket original y recupera en el archivo ignorado la línea `bucket = "nombre-real-del-bucket"`. Comprueba en S3 la clave del estado `migaraje/hito4/terraform.tfstate` con su historial. Nunca compartas el objeto. Si esperabas encontrarlo y falta, aclara qué ha ocurrido antes de seguir.

El operador necesita los permisos del H4 para Terraform, IAM y Session Manager, además de enviar el documento de operación H5 a su instancia y leer el resultado de Run Command. Las credenciales de los dos usuarios técnicos se reservan para Actions. Mantén en GitHub los entornos `h4-audit` y `production` limitados a la rama `main`, sus permisos de GHCR y la protección de rama.

```powershell
python -X utf8 scripts/hito4.py prepare
$cfg = Get-Content "$tf/terraform.tfvars.json" -Raw -Encoding UTF8 | ConvertFrom-Json
aws ec2 describe-images --owners 099720109477 --image-ids $cfg.ami --query "Images[].{State:State,Name:Name}" --output table
```

Se comprueban propietario, región y protección de S3, política de ramas y catálogo EC2. Espera una AMI Canonical Ubuntu 24.04 x86_64 `available`. Si ya no existe, verifica primero el estado vacío del paso 3. Con estado vacío, mueve solo `infra/terraform/cd/terraform.tfvars.json` a una copia privada fuera del árbol de trabajo, repite `prepare` y comprueba la nueva AMI. Si hay un error de permisos o saldo, no fuerces el aprovisionamiento.

## 3. Inicializar y leer el primer plan

Reutiliza el directorio **cd**. No ejecutes apply en el directorio aws de H3. El H5 mantiene los nombres, etiquetas y clave de estado del H4 para reutilizar sus contratos.

```powershell
$env:TF_VAR_h5_public = "false"
terraform "-chdir=$tf" init -reconfigure -lockfile=readonly "-backend-config=backend.hcl"
terraform "-chdir=$tf" validate
terraform "-chdir=$tf" workspace show
terraform "-chdir=$tf" state list
```

Espera validación correcta, espacio `default` y ningún recurso gestionado de H4 pendiente. Un error de lectura del estado requiere revisar S3 antes de continuar. Si existen recursos, investiga los que ya están activos. No crees una segunda copia.

```powershell
terraform "-chdir=$tf" plan "-out=h5-base.tfplan"
terraform "-chdir=$tf" show h5-base.tfplan
```

Con el laboratorio retirado la referencia es **28 altas, 0 cambios y 0 bajas**. Revisa VPC, EC2 en `eu-north-1a`, dos EBS cifrados, roles, usuarios, documento SSM y ausencia de entradas al grupo. Conserva los planes solo en privado. Un plan guardado se aplica directamente sin otra pregunta.

## 4. Crear el entorno privado y esperar al servidor

Solo con el plan revisado y tiempo suficiente para la retirada, ejecuta el primer apply.

```powershell
terraform "-chdir=$tf" apply h5-base.tfplan
$id = terraform "-chdir=$tf" output -raw instance_id
$sg = terraform "-chdir=$tf" output -raw security_group_id
$vols = aws ec2 describe-volumes --filters "Name=attachment.instance-id,Values=$id" --query "Volumes[].VolumeId" --output json | ConvertFrom-Json
$vols.Count
aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$id" --query "InstanceInformationList[].PingStatus" --output text
```

Se esperan dos discos. Repite la última consulta hasta `Online`. Si tarda, revisa los controles de EC2, las rutas de salida y el perfil SSM. Conecta desde PowerShell.

```powershell
aws ssm start-session --target $id
```

En la sesión Bash de Ubuntu ejecuta lo siguiente.

```bash
sudo cloud-init status --wait
sudo test -f /opt/migaraje/ready && echo HOST_READY
sudo mountpoint /mnt/migaraje-data
sudo docker compose version
sudo nginx -t
sudo test ! -e /etc/nginx/sites-enabled/default && echo DEFAULT_REMOVED
command -v snap
exit
```

Espera `done`, `HOST_READY`, partición montada, Compose, Nginx válido, `DEFAULT_REMOVED` y ruta de snap. Si algo falla revisa `/var/log/cloud-init-output.log` en privado. Todavía no debe haber una aplicación publicada. El CD iniciará base de datos, migraciones y contenedores automáticamente.

## 5. Activar la entrada HTTPS

```powershell
$env:TF_VAR_h5_public = "true"
terraform "-chdir=$tf" plan "-out=h5-public.tfplan"
terraform "-chdir=$tf" show h5-public.tfplan
```

Se esperan solo **3 altas**. Son las reglas IPv4 TCP 80 y 443 y el documento SSM que utiliza la autora. Los puertos de SSH, PostgreSQL, Gateway, microservicios, 8081, 18081 y 28081 siguen privados. Si hay reemplazos o eliminaciones, detente. Después de revisar, ejecuta lo siguiente.

```powershell
terraform "-chdir=$tf" apply h5-public.tfplan
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
aws ec2 describe-security-groups --group-ids $sg --query "SecurityGroups[0].IpPermissions[].{From:FromPort,To:ToPort,Proto:IpProtocol,IPv4:IpRanges[].CidrIp}" --output json
python -X utf8 scripts/hito5.py ready
```

El plan debe devolver 0. Un 1 indica error y un 2 indica diferencias que debes revisar. Espera dos reglas TCP individuales para 80 y 443 desde `0.0.0.0/0`, `ready` verdadero y la versión de Compose. La comprobación valida EC2, etiquetas, IMDSv2, grupo, IP y ejecución del nuevo documento por SSM. Si falla por permisos, revisa `ssm:SendCommand` sobre el documento H5 y esta EC2 y `ssm:GetCommandInvocation` del perfil operador. No abras SSH ni amplíes los permisos del rol de CD.

**Mantén `$env:TF_VAR_h5_public = "true"`** mientras exista la parte pública. Si abres otra PowerShell restablece las variables del paso 2, esta variable y las salidas del paso 4 sin repetir ningún apply.

## 6. Restaurar los permisos de GitHub

Con CD desactivado, abre IAM → Usuarios y en otra pestaña GitHub → MiGaraje → Settings → Environments. En cada usuario de la tabla entra en Credenciales de seguridad → Crear clave de acceso. Elige servicio externo y deja vacía la descripción opcional para evitar etiquetas adicionales. Crea una sola clave por usuario. Si ya hay claves, averigua su origen antes de continuar.

| Usuario de IAM | Entorno de GitHub | Secretos de ese entorno |
|---|---|---|
| `migaraje-h4-audit-ci` | `h4-audit` | `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY` |
| `migaraje-h4-deploy-ci` | `production` | `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY` |

Cada entorno recibe su propio par. Usa Add environment secret o actualiza el existente. Evita CSV, terminal, capturas, chats e historial del portapapeles. Para un disco de datos **nuevo**, ejecuta el bloque.

```powershell
python -X utf8 scripts/hito4.py settings --init-secrets
gh variable set H4_SIMULATE_FAILURE --env production --body false -R $repo
gh variable set H5_PUBLIC --body true -R $repo
gh variable get H5_PUBLIC -R $repo
gh secret list --env h4-audit -R $repo
gh secret list --env production -R $repo
terraform "-chdir=$tf" plan -detailed-exitcode
$LASTEXITCODE
```

Se espera `true` y plan 0. El asistente actualiza ambos `AWS_ROLE_ARN`, `TF_BUCKET` y `H4_AMI`. Conserva los secretos de aplicación existentes y crea solo los ausentes. Si estás recuperando una base previa usa `settings` sin `--init-secrets` y recupera sus secretos originales. No dupliques `H5_PUBLIC` dentro del entorno. Es una variable del repositorio que alinea la auditoría con el plan local.

## 7. Integrar la PR y esperar a CI y CD

Confirma que la PR tiene solo tus cambios y que los checks obligatorios están en verde. Activa CD solo en ese momento.

```powershell
gh pr checks $rama -R $repo
gh variable set H4_ENABLED --body true -R $repo
gh variable get H4_ENABLED -R $repo
gh pr view $rama --web -R $repo
```

Tras comprobar `true`, integra la PR en `main` desde GitHub con el método permitido. No hagas un push directo. Espera el merge y actualiza tu copia.

```powershell
git switch main
git pull --ff-only origin main
$sha = git rev-parse HEAD
$sha
gh run list -R $repo --branch main --limit 8 --json databaseId,workflowName,event,headSha,conclusion,url
```

1. Localiza **MiGaraje CI**, evento `push`, con ese SHA. Espera las pruebas y la publicación de las siete imágenes.
2. Abre **MiGaraje CD**, evento `workflow_run`. Los cuatro trabajos deben haberse ejecutado de verdad y estar en verde. Revisa `trust`, `audit` con plan 0 y puertos 80/443, `images` con siete digests y `deploy` con `HEALTH_OK` y `DEPLOYED`. En una instalación nueva se espera normalmente blue.
3. Conserva los ID numéricos de ambos runs y la URL de cada uno. Desactiva los siguientes despliegues automáticos al acabar el CD. Esta variable no apaga EC2.

```powershell
$ci = Read-Host "ID de MiGaraje CI push en main"
$cd = Read-Host "ID de MiGaraje CD correspondiente"
gh run view $ci -R $repo
gh run view $cd -R $repo
gh variable set H4_ENABLED --body false -R $repo
gh variable get H4_ENABLED -R $repo
```

Evita cambios de `main` hasta terminar el ensayo. Si el CD aparece omitido o la rama ya se integró antes, consulta el paso 16. No ejecutes Compose manualmente en la EC2.

## 8. Activar HTTPS y comprobar la web pública

Se emplea la IPv4 pública de esta EC2. El documento SSM comprueba el proxy privado de H4, instala Certbot mediante snap si hace falta, prepara el desafío HTTP-01 y configura Nginx con un certificado de IP de corta duración. El puerto 80 devuelve 404 fuera del desafío. El 443 sirve la aplicación y la API bajo el mismo origen a través de `127.0.0.1:8081`. No hace falta comprar un dominio.

Lee el [acuerdo de suscripción de Let's Encrypt](https://letsencrypt.org/repository/) y su [explicación sobre certificados para IP](https://letsencrypt.org/2026/03/11/shorter-certs-certbot/). Solo si lo aceptas, ejecuta la orden con `--accept-le-tos`. Solicita un certificado público real para la IP, sin registrar correo de contacto. La dirección quedará asociada a un certificado público.

```powershell
python -X utf8 scripts/hito5.py enable --accept-le-tos
python -X utf8 scripts/hito5.py check
$url = python -X utf8 scripts/hito5.py url
if ($LASTEXITCODE -ne 0 -or $url -notmatch '^https://[0-9.]+$') { throw "Revisa la URL" }
$url
curl.exe -sSI "$url/" | Select-String 'HTTP/|X-MiGaraje-Release'
curl.exe -fsS "$url/health/live"
curl.exe -fsS "$url/health/ready"
curl.exe -i "$url/api/vehicles"
```

Comprueba 200 en la portada, cabecera con color y SHA de main, respuestas de salud `ok` y 401 al consultar vehículos sin sesión. `check` comprueba también `/health` y `/api/auth/me`. El cliente valida el certificado. Si el navegador avisa o el nombre falla, detente. Nunca uses `-k`, una dirección del mes anterior o el túnel de H4 para esta prueba.

En la consola de AWS abre EC2 → Instancias → instancia de MiGaraje → Conectar → Session Manager. Comprueba en Bash el certificado y el temporizador de renovación. Existe un hook para recargar Nginx tras renovar.

```bash
sudo /snap/bin/certbot certificates
sudo systemctl list-timers --all | grep -i certbot
sudo docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

Los certificados de IP duran alrededor de seis días. Para ventanas largas, verifica el temporizador y ejecuta una prueba de renovación supervisada con `sudo /snap/bin/certbot renew --dry-run` manteniendo el puerto 80 disponible. Comprueba diariamente la validez y la web desde fuera. No publiques los listados de cuentas, rutas de certificados ni claves privadas.

## 9. Crear la cuenta sintética y comprobar acceso externo

En PowerShell genera un alias y guárdalo por separado con una contraseña nueva de prueba de 14 a 100 caracteres. Usa solo datos ficticios. El script pide que introduzcas ambos de forma interactiva y oculta la contraseña.

```powershell
$correoDemo = "h5-" + [guid]::NewGuid().ToString("N").Substring(0,12) + "@example.com"
$correoDemo
python -X utf8 scripts/hito5.py seed
```

`seed` intenta iniciar sesión. Si el usuario no existe intenta registrarlo como usuario normal. Crea un Toyota Corolla híbrido de 2022 con 45.000 km y un cambio de aceite de 90 €. Comprueba vehículos y estadísticas. Al repetir con la misma cuenta no duplica el ejemplo y se detiene ante un conjunto incompatible. Guarda las credenciales de manera privada para el ensayo.

1. Abre la dirección `https://...` de `$url` en el móvil con datos móviles y sin Wi-Fi, o desde otra red. Comprueba el certificado sin excepciones.
2. Entra con la cuenta de prueba. Comprueba el Toyota, el historial y los 90 €. Cierra sesión, vuelve a entrar y verifica los mismos datos. La persistencia se refiere al despliegue actual.
3. Guarda una captura que muestre la dirección y el resultado. Oculta el correo, datos personales, otros sitios, usuario local y notificaciones. Una captura de la dirección no incluye la contraseña. Si la profesora necesita credenciales, acuerda un canal privado y usa otra cuenta para no alterar la de medición.
4. Si planeas publicar la URL, anota el inicio y fin previstos de la evaluación con zona horaria. La portada final debe señalar la URL vigente y su disponibilidad. Marca fuera de servicio la dirección antigua al retirarla.

## 10. Medir carga desde Windows y observar AWS

**Antes de empezar** comprueba que el cliente es tu PC fuera de AWS, la EC2 es tuya, la URL coincide con la consola, los relojes están sincronizados, la web está sana, hay saldo y te quedan al menos 15 minutos para el ensayo además del tiempo para retirar. Cierra tareas pesadas. No hagas un segundo despliegue durante la medición. La ubicación se guarda en el informe. Sustituye el ejemplo por tu ubicación aproximada real, sin calle, IP del cliente ni datos personales.

```powershell
python -X utf8 scripts/hito5.py check
$ubicacion = Read-Host "Ubicacion general del cliente, por ejemplo Granada, Espana, PC externo"
python -X utf8 -u scripts/hito5.py load --confirm $url --client "$ubicacion" --minutes 15
$LASTEXITCODE
```

Usa la misma cuenta del paso 9. El comando verifica la EC2 actual y el SHA de `main`, la URL confirmada, HTTPS, el usuario y el conjunto de datos. **Anota el identificador de ocho caracteres** que imprime. El muestreo arranca en EC2 a través de SSM. k6 se ejecuta en el Docker del PC con `--rm` y la contraseña en el entorno temporal del contenedor. Utiliza un equipo de confianza. No compartas el entorno ni la salida completa de inspect.

| Fase | VU simultáneos | Duración | Qué permite comprobar |
|---|---:|---:|---|
| smoke | 1 | 12 s | Autenticación, respuestas y contenido antes de avanzar |
| baseline | 1 | 30 s | Referencia sin concurrencia adicional |
| load | 3 | 45 s | Carga sostenida |
| stress | 6 | 30 s | Presión controlada al duplicar usuarios |
| recovery | 1 | 30 s | Vuelta a la misma concurrencia de referencia |

Son 147 s de carga programada, más intervalos de 5 s entre fases de la suite, inicios de sesión, verificación y recogida. Reserva 3–5 min de ejecución normal. Se leen `/api/vehicles` y `/api/statistics/summary` con pausa de 500 ms por iteración y timeout de 4 s por petición. El tráfico es de lectura y comparte una cuenta. La carga es acotada y puede terminar sin alcanzar saturación.

**Criterios de parada.** La autenticación inválida, un 401/403 o tres fallos consecutivos de un VU interrumpen la prueba. k6 puede abortar al evaluar una tasa agregada de fallos igual o superior al 10 % tras 5 s. El smoke exige cero fallos. Cada fase requiere lecturas y cero cuerpos 200 inválidos. Si falla el smoke se omite la suite. El lanzador limita cada proceso y comprueba el margen antes de cada perfil. `--minutes` representa minutos disponibles para iniciar la prueba y la suite. No supervisa el saldo real, ni cierra la EC2, ni programa un apagado.

Interrumpe con Ctrl+C si se agota el presupuesto, cambia la versión, falla la salud o el servicio se degrada de forma preocupante. En otra PowerShell usa `docker ps --filter "name=migaraje-h5-"` y, si un proceso de esta prueba siguiera vivo, `docker stop NOMBRE_EXACTO` solo para ese contenedor local. El muestreador remoto se detiene al recoger los resultados o a los seis minutos. Conserva cualquier intento parcial con su motivo.

### Evidencia desde la consola de AWS

Durante la prueba, en la sesión Bash de la consola del paso 8, comprueba los datos sin mostrar el entorno de contenedores. El primer bloque puede repetirse en las fases largas. El muestreador automático es el que cubre las cinco fases.

```bash
date -u
sudo docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'
sudo docker ps --format 'table {{.Names}}\t{{.Status}}'
```

Sustituye los ocho caracteres por el identificador real. Estas líneas buscan un evento del ensayo. El identificador de una fase forma parte del UUID de correlación.

```bash
trial=1234abcd
color=$(sudo cat /opt/migaraje/worker/active)
sudo docker logs --since 10m "migaraje-$color-gateway-service-1" 2>&1 | grep -F "$trial-000" | tail -1
sudo docker logs --since 10m "migaraje-$color-vehicles-service-1" 2>&1 | grep -F "$trial-000" | tail -1
```

Las dos últimas líneas pueden ser de peticiones distintas. Para ilustrar la misma lectura, toma el `request_id` de un GET `/api/vehicles` y filtra ambos contenedores por ese UUID completo. Los detalles del informe también incluyen pares correlacionados. Guarda una captura recortada del evento JSON en la consola y otra de recursos. Oculta los ID de cuenta, sesión e instancia, ARN, claves, rutas privadas y cualquier dato del usuario. No publiques logs completos.

## 11. Verificar los resultados antes de cerrar AWS

```powershell
$ensayo = Read-Host "Identificador de ocho caracteres del ensayo"
if ($ensayo -notmatch '^[a-f0-9]{8}$') { throw "Revisa el identificador" }
$carpeta = ".h5-local/$ensayo"
Get-ChildItem "$carpeta/publicar" | Select-Object Name,Length
Get-Content "$carpeta/publicar/README.md" -Encoding UTF8
Get-Content "$carpeta/publicar/stress-detalle.json" -Raw -Encoding UTF8 | ConvertFrom-Json | Select-Object gateway_count,client_utc,gateway_utc
python -X utf8 scripts/hito5.py check
```

- El lanzador debe terminar con código 0 y mostrar las cinco fases. Revisa las dos tablas, los eventos y muestras por fase, la cabecera de versión y los indicadores de abortos. Compara los ocho contenedores, incluidos PostgreSQL y el frontend. Si hay un error de transporte o una respuesta rechazada antes del Gateway pueden diferir los conteos.
- Si falló solo la descarga, con **la misma EC2, la misma versión y antes de cerrar**, usa `python -X utf8 scripts/hito5.py collect --trial $ensayo`. Si ya tienes `ec2.json`, regenera sin AWS con `python -X utf8 scripts/hito5.py report --trial $ensayo`. Estos comandos reescriben el informe generado. Haz las anotaciones manuales en la copia de docs.
- Si se indica **Evidencia parcial**, conserva lo obtenido, identifica la fase y corrige la causa. Repite el paso 10 solo cuando siga siendo seguro y haya margen. Cada intento usa una carpeta distinta. No completes datos faltantes con cifras locales.

### Cómo se interpretan las mediciones

El [script de carga](../tests/load/migaraje.js) asigna un UUID por lectura que permite identificar ensayo y fase sin enviar credenciales en las etiquetas. Se registran los tiempos del cliente y del Gateway. El [muestreador](../deploy/hito5_host.py) toma CPU del host con diferencias de `/proc/stat`, RAM desde `MemAvailable`, CPU y memoria por contenedor con `docker stats` y su salud con `docker inspect`, aproximadamente cada 2,5 s. Un contenedor puede usar más del 100 % de CPU al ocupar varios núcleos. La memoria conjunta de contenedores y la RAM del host miden cosas distintas.

El [informe](../scripts/h5_report.py) selecciona muestras UTC dentro de la ventana observada en el Gateway usando el reloj de EC2. Guarda eventos permitidos y datos de recursos por fase. Espera al menos dos muestras útiles y un evento por fase. Los intervalos son discretos y pueden omitir picos. Las muestras del informe no equivalen a vigilancia continua.

RPS se calcula sobre la duración programada de cada fase completada. Los percentiles de duración HTTP de k6 agregan ambas rutas. El denominador de cada tasa es el total de lecturas de esa fase, excluyendo el login. Fallo significa respuesta distinta de 200, transporte fallido o 200 con contenido inválido. La tasa 5xx cuenta solo estados 500 a 599 divididos por ese mismo total. 4xx, timeouts y fallos generales se pueden solapar.

Se definen antes de medir dos criterios orientativos. Hay indicios de saturación si al pasar de 3 a 6 VU los RPS crecen menos del 10 % y además el p95 sube al menos el 50 % o aumenta la tasa de fallos. Se considera recuperación si con 1 VU los RPS vuelven a ±15 % de la referencia, el p95 no supera en más del 20 % el inicial, no aumenta la tasa de fallos y no aparecen muestras con salud degradada. El informe indica si se cumplen y propone una mejora según lo observado.

Valora manualmente si intervienen red, caché, límites del proxy, número de muestras o carga del PC. Un único servidor con despliegue blue-green cambia de versión sin añadir máquinas. Aquí no se configura autoescalado. Informa de los RPS alcanzados y de cualquier pérdida de rendimiento, sin atribuir capacidad máxima si el ensayo no la demuestra.

## 12. Guardar la evidencia de #44 y #45

Usa el ID numérico de **CI push**, guardado en el paso 7, y las fechas UTC reales acordadas con la profesora. La letra Z indica UTC. En invierno, las 10:00 en la España peninsular corresponden a las 09:00 UTC. Si aún no tienes fecha, conserva los ficheros, enlaces e ID y espera a confirmarla. Puedes generar esta parte después de retirar EC2 mientras estén accesibles los registros de Actions.

```powershell
$ci = Read-Host "ID de CI push del despliegue medido"
$inicio = Read-Host "Inicio previsto UTC, formato AAAA-MM-DDTHH:MMZ"
$fin = Read-Host "Fin previsto UTC, formato AAAA-MM-DDTHH:MMZ"
python -X utf8 scripts/hito5.py evidence --trial $ensayo --ci $ci --from-utc $inicio --until-utc $fin
Get-Content "$carpeta/publicar/DESPLIEGUE.md" -Encoding UTF8
```

El ensayo guarda el número e intento de CD leídos en la EC2. El comando comprueba el vínculo con CI, el SHA, la auditoría sin diferencias, las reglas de entrada y el resultado del despliegue. Genera un resumen acotado. Si el proveedor ya no conserva los logs, registra manualmente en DESPLIEGUE.md los resultados verificables y los enlaces, dejando constancia de la limitación.

Revisa el contenido antes de publicar. Solo se trasladan los archivos del subdirectorio `publicar`. No uses `git add -f` ni subas `.h5-local`, datos de la cuenta, volcados o planes.

```powershell
$destino = "docs/evidencias_hito5/aws/$ensayo"
if (Test-Path $destino) { throw "Revisa la copia anterior antes de sustituirla" }
New-Item -ItemType Directory -Path $destino | Out-Null
Copy-Item -Path "$carpeta/publicar/*" -Destination $destino
Get-ChildItem $destino | Select-Object Name, Length
```

Se esperan el informe, el resumen de despliegue, contexto, smoke, suite y cinco detalles. Incorpora solo capturas revisadas. Añade al final de DESPLIEGUE.md, en esa copia, una anotación con las observaciones reales que faltan.

| Evidencia | Anotación que debes completar con lo observado |
|---|---|
| Acceso desde otra red | Hora UTC, navegador y tipo de red, TLS válido, sesión, vehículo y 90 €. Adjunta la imagen `acceso.png` si la tienes. |
| Consola AWS | Fecha UTC, fase, evento JSON de Session Manager y captura de recursos. Enlaza `evento.png` y `recursos.png` si los guardaste. |
| Coste | Control acordado, tiempo de uso, revisión del saldo y alcance de los recursos conservados. Evita publicar información de facturación personal. |
| Disponibilidad | Apertura, revisiones durante la franja, incidencias y hora real de cierre. Distingue la medición del periodo de evaluación. |
| Retirada | Resultado real del plan y comprobación posterior del paso 15. Solo cuando se haya efectuado. |

En Markdown una captura en la misma carpeta se enlaza con `![Acceso desde datos móviles](acceso.png)`. Antes de retirar, confirma que tienes los dos JSON de k6, los cinco detalles, los enlaces a Actions, las capturas y una copia local de todo el ensayo. La publicación y redacción se pueden terminar sin EC2.

## 13. Cerrar el acceso cuando termine la evaluación

Si aún debe estar accesible, deja la web encendida, comprueba los avisos de presupuesto, verifica periódicamente la URL con navegador y curl y mantén CD desactivado. Puedes revocar las claves técnicas del paso 14 en cuanto finalicen los trabajos y no se necesiten más despliegues. El acceso web y el muestreo del operador no dependen de esas claves. Si se ha publicado otro commit en main, `check` rechazará el SHA antiguo. Contrasta entonces la cabecera con el SHA realmente desplegado.

**Si la evaluación ya ha terminado** o era una sesión de ensayo con otra ventana concertada, inicia la retirada. Comprueba en Actions que no hay trabajos de CD en cola o en curso. No interrumpas una sustitución o un rollback. Si vas a conservar otros datos distintos de la demo, prepara y verifica antes una copia privada. El bucket de Terraform no es una copia de PostgreSQL.

```powershell
gh variable set H4_ENABLED --body false -R $repo
gh variable get H4_ENABLED -R $repo
gh run list -R $repo --workflow cd.yml --limit 5 --json status,conclusion,url
gh variable set H5_PUBLIC --body false -R $repo
gh variable get H5_PUBLIC -R $repo
$env:TF_VAR_h5_public = "true"
$id = terraform "-chdir=$tf" output -raw instance_id
$vols = aws ec2 describe-volumes --filters "Name=attachment.instance-id,Values=$id" --query "Volumes[].VolumeId" --output json | ConvertFrom-Json
$vols.Count
python -X utf8 scripts/hito5.py close
```

Deben quedar ambas variables de GitHub en `false`. La variable local sigue en `true` para representar el entorno que vas a retirar. El comando `close` retira la configuración de Nginx en 80/443. **EC2 y los discos siguen consumiendo**. Comprueba que deja de servir el sitio mientras la IP aún pertenece a tu instancia. Si se publicó el enlace, actualiza el aviso de disponibilidad. No visites la IP antigua una vez liberada.

Solo si ya no necesitas la aplicación y vas a eliminar la infraestructura, detén los contenedores del proyecto, sincroniza y desmonta el volumen de datos.

```powershell
python -X utf8 scripts/hito5.py quiesce --confirm-instance $id
```

Espera `public: False` y `unmounted: True`. No lo repitas si ya se desmontó. Si falla, revisa Session Manager y el paso 16. Cierra las sesiones de consola que queden abiertas.

## 14. Retirar claves y destruir el laboratorio

1. En IAM → Usuarios → Credenciales de seguridad, desactiva y elimina las claves creadas para `migaraje-h4-audit-ci` y `migaraje-h4-deploy-ci`. Verifica que sean las de esta práctica. Los usuarios tienen `force_destroy = false` y Terraform no elimina usuarios con claves pendientes.
2. En GitHub → Settings → Environments, elimina de **cada uno** de los entornos `h4-audit` y `production` únicamente `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` y `AWS_ROLE_ARN`. Conserva los entornos, sus restricciones y el resto de configuración privada. Si ya las revocaste, verifica el resultado.
3. En PowerShell confirma la identidad, los dos ceros de claves y el estado. No elimines el perfil con el que usas Terraform.

```powershell
aws sts get-caller-identity --query Account --output text
aws iam list-access-keys --user-name migaraje-h4-audit-ci --query "length(AccessKeyMetadata)" --output text
aws iam list-access-keys --user-name migaraje-h4-deploy-ci --query "length(AccessKeyMetadata)" --output text
terraform "-chdir=$tf" workspace show
terraform "-chdir=$tf" state list
terraform "-chdir=$tf" plan -destroy "-out=h5-retirar.tfplan"
terraform "-chdir=$tf" show h5-retirar.tfplan
```

Con el laboratorio completo se esperan **0 altas, 0 cambios y 31 bajas**. Con solo la base son 28. Si un apply se quedó a medias la cifra puede variar. Comprueba recurso a recurso que son los de esta práctica y no hay bucket S3, recursos de otra persona o infraestructura ajena. Comprueba que la EC2 y el volumen son los tuyos. Si hay discrepancias, no ejecutes el plan hasta aclararlas.

> **Acción irreversible.** El siguiente comando aplica el plan guardado sin más confirmación. Destruye la instancia, el volumen de PostgreSQL, el disco raíz, los usuarios y roles técnicos, los documentos SSM y la red de la práctica. La infraestructura se puede recrear. La base anterior y la IP no se recuperan con Terraform.

```powershell
terraform "-chdir=$tf" apply h5-retirar.tfplan
$LASTEXITCODE
```

Exige código 0 y `Destroy complete!` o el resumen equivalente de recursos destruidos. Ante un fallo, revisa qué quedó, resuelve el bloqueo y genera un nuevo plan de retirada. Un plan anterior puede haber quedado obsoleto.

## 15. Comprobar el cierre y publicar lo revisado

```powershell
$env:TF_VAR_h5_public = "false"
terraform "-chdir=$tf" state list
terraform "-chdir=$tf" plan -destroy -detailed-exitcode
$LASTEXITCODE
aws ec2 describe-instances --filters "Name=tag:Name,Values=migaraje-h4-ec2" "Name=instance-state-name,Values=pending,running,stopping,stopped,shutting-down" --query "length(Reservations[].Instances[])" --output text
if ($vols.Count -eq 2) {
    $filtro = "Name=volume-id,Values=" + ($vols -join ",")
    aws ec2 describe-volumes --filters $filtro --query "length(Volumes)" --output text
    aws ec2 describe-snapshots --owner-ids self --filters $filtro --query "length(Snapshots)" --output text
}
aws ec2 describe-volumes --query "length(Volumes)" --output text
aws ec2 describe-snapshots --owner-ids self --query "length(Snapshots)" --output text
aws ec2 describe-addresses --query "length(Addresses)" --output text
aws ssm describe-parameters --parameter-filters "Key=Path,Option=Recursive,Values=/migaraje/h4/run" --query "length(Parameters)" --output text
gh variable get H4_ENABLED -R $repo
gh variable get H5_PUBLIC -R $repo
```

Espera estado sin recursos gestionados, plan de destrucción con código 0, ninguna EC2 activa del laboratorio, ningún disco o snapshot de esos ID, ninguna credencial temporal pendiente en Parameter Store y ambas variables en `false`. Una instancia `terminated` puede seguir visible un tiempo. Las consultas globales de discos, snapshots e IP elásticas son regionales y pueden incluir otros proyectos. Nunca elimines algo solo por aparecer en esos recuentos. La IPv4 automática se comprueba por la retirada de la instancia. `describe-addresses` enumera las Elastic IP.

Revisa el panel de facturación más tarde, por el retraso de los datos. Mantén el bucket S3 y su historial de estado, los perfiles locales, `backend.hcl`, el archivo de variables privado, el código, los archivos de bloqueo versionados y las evidencias revisadas. Cuando ya no los necesites, borra solo los tres planes locales de esta sesión.

```powershell
Remove-Item -LiteralPath "$tf/h5-base.tfplan","$tf/h5-public.tfplan","$tf/h5-retirar.tfplan" -ErrorAction SilentlyContinue
git status --short
```

Para publicar las pruebas desde main actualizado y con el directorio de evidencias todavía sin añadir, usa otra rama. Si cambiaste de sesión, vuelve a definir `$repo`, `$ensayo` y `$destino` como antes. Conserva los archivos no versionados. Si Git avisa de conflictos, revisa qué cambios locales tienes antes de continuar.

```powershell
git switch main
git pull --ff-only origin main
git switch -c docs/hito5-evidencias-aws
git add -- "$destino"
git diff --cached --stat
git diff --cached --check
git diff --cached
```

Revisa manualmente cada imagen, los enlaces y los valores. Incluye la comparación con la referencia, la recuperación, la incertidumbre, los fallos o su ausencia y una mejora fundamentada. Solo después publica los archivos elegidos.

```powershell
git commit -m "docs: evidencias de HTTPS y rendimiento en AWS (#44, #45)"
git push -u origin docs/hito5-evidencias-aws
gh pr create -R $repo --base main --head docs/hito5-evidencias-aws --title "Hito 5 · Evidencias de AWS y k6" --body "Refs #44, refs #45. Resultados medidos y analisis del despliegue."
gh pr checks docs/hito5-evidencias-aws -R $repo --watch
```

Integra tras la revisión y los checks. Cierra #45 cuando las cinco fases estén documentadas con sus mediciones y conclusiones. Para #44 comprueba el acceso externo, los registros, el alcance de red, la evidencia y el cumplimiento de la ventana acordada. Si has retirado un ensayo antes de la evaluación, queda pendiente reabrir y mantener el enlace. El README final y la publicación de v1.0.0 siguen siendo trabajos de #46 y #47.

## 16. Recuperarse de problemas y volver para la defensa

| Situación | Acción |
|---|---|
| Se cerró PowerShell | Recupera las variables y la sesión del paso 2, el valor de `TF_VAR_h5_public` apropiado y los outputs. Consulta el estado y los runs, sin volver a crear recursos. |
| CI verde y CD omitido | Comprueba que se trató de un push a main, que el SHA sigue siendo el actual, que H4_ENABLED y H5_PUBLIC estén en true y que H4_SIMULATE_FAILURE esté en false. Con AWS ya preparado, vuelve a ejecutar **todos los jobs de la CI push** con `gh run rerun $ci -R $repo`. Un inicio manual de CI mediante workflow_dispatch no cumple el filtro de CD. |
| Falló audit | Plan 1 indica error de ejecución. Plan 2 indica diferencias. Compara SHA, AMI, variables, etiquetas, formato LF y plan local. No desactives la auditoría. Si corriges una configuración, revisa un nuevo plan y exige 0 antes de repetir. |
| Falló la solicitud de certificado | Usa Run Command y Session Manager. Comprueba IP de la instancia, entrada 80, conectividad, versión de snap Certbot 5.4 o superior, `sudo nginx -t` y `/var/log/letsencrypt/letsencrypt.log` en privado. Corrige el problema antes de repetir. Evita reintentos seguidos por los límites de emisión. |
| Faltan resultados | Comprueba la carpeta del ensayo y la misma EC2 antes de cerrar. Usa collect para recuperar muestras o report para regenerar localmente. Una pérdida de logs o reinicio puede requerir repetir. |
| Falló la creación antes de publicar | Desactiva las dos variables de GitHub y espera el fin de las operaciones. Revisa state list. Si no existen el documento H5 o las reglas, omite los comandos H5 que los necesitan. Retira solo las claves que sí llegaste a crear y revisa el plan de destrucción del estado parcial. |
| No responde quiesce | Si hay acceso por Session Manager, comprueba `sudo docker ps`, detén por nombre solo los contenedores del proyecto, primero las aplicaciones y al final PostgreSQL. Usa `sudo sync` y comprueba el montaje con `sudo mountpoint /mnt/migaraje-data`. Si sigue montado y sin uso, ejecuta `sudo umount /mnt/migaraje-data`. No fuerces el desmontaje. Si no hay acceso y debes retirar la EC2, comprueba la instancia concreta y la ausencia de datos que conservar. Detenla desde EC2, espera a stopped y revisa un plan de retirada actualizado. Una EC2 parada aún conserva discos. |
| Falló destroy | Revisa la causa y el estado. Una clave IAM restante bloquea la eliminación del usuario. Tras corregir, crea y revisa un nuevo plan de destrucción y repite el paso 15. No borres el estado ni fuerces el desbloqueo con otra operación activa. |

### Segunda ventana, un mes después

1. Unos días antes revisa la fecha del plan gratuito, el acceso a S3 y las herramientas. Prepara una segunda franja. Un ensayo previo de defensa requiere su propio cierre.
2. En main actualizado repite los pasos 2 a 6. Ya tienes el código H5. Omite la comprobación de la rama inicial y no reapliques planes guardados del ensayo anterior. Se recrearán usuarios y necesitarás claves nuevas.
3. Para el paso 7 usa una CI de evento push del **SHA actual** de main. Si la ejecución sigue dentro del [plazo de reejecución de GitHub](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), activa CD y repite la CI entera para generar de nuevo imágenes y artefactos. Si han pasado más de 30 días, prepara una PR de documentación real con la ventana de defensa y fusiónala cuando el entorno esté listo. Así habrá otro push válido. Identifica el nuevo SHA si difiere del etiquetado. No muevas la etiqueta de entrega.
4. Si necesitas demostrar exactamente el SHA etiquetado y ya no se puede repetir su CI, planifica antes una vía de publicación aprobada. El CD actual solo admite la cabeza de main. Conserva la trazabilidad de la versión evaluada.
5. Con el nuevo CD correcto desactiva H4_ENABLED. Repite los pasos 8 y 9. Obtén la nueva URL desde Terraform, emite su certificado, recrea el ejemplo con seed y comprueba el acceso externo. Actualiza la dirección que vayas a enseñar. Las métricas del ensayo previo pueden mostrarse desde docs sin repetir la carga.
6. Tras la defensa, repite los pasos 13 a 15. Si la cuenta, el plan o la conectividad impiden la demostración, conserva la [demo local](HITO5_OBSERVABILIDAD_K6.md) y las evidencias de AWS claramente identificadas como respaldo.

## Referencias

- [Enunciado del Hito 5](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito5.md)
- [AWS Free Tier y vigencia de créditos](https://aws.amazon.com/free/free-tier-faqs/)
- [Tarifas de IPv4 pública](https://aws.amazon.com/vpc/pricing/) y [volúmenes EBS](https://aws.amazon.com/ebs/pricing/)
- [Sesiones de AWS Systems Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html)
- [Finalización de instancias EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/terminating-instances.html)
- [Documentación de k6 del proyecto](../tests/load/README.md)
