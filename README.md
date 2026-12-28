<p align="center">
  <img src="MiGaraje.png" alt="Logo de MiGaraje" width="160">
</p>

# MiGaraje - Mantenimiento de vehículos

MiGaraje reúne en una aplicación web el historial de tus vehículos, los gastos y las próximas revisiones por fecha o kilometraje.

[Guía para nuevos usuarios](README_GLOBAL.md) - [Ejecutar en local](#ejecución-local) - [Ver la aplicación en el móvil](docs/evidencias_hito5/aws/bd899b29/DESPLIEGUE.md#2-qué-pudo-hacer-un-usuario-desde-otra-red) - [Informe de AWS](docs/evidencias_hito5/aws/bd899b29/README.md)

[![MiGaraje CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml/badge.svg)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml)
[![MiGaraje CD](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/cd.yml/badge.svg)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/cd.yml)
[![Terraform CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml/badge.svg)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml)
[![Release](https://img.shields.io/github/v/release/MercheLorenzo/MiGaraje?color=success)](https://github.com/MercheLorenzo/MiGaraje/releases)

<!-- disponibilidad-inicio -->
> **Demo en AWS - Dirección temporal.** El 27 de diciembre de 2026 se verificó el acceso público por HTTPS desde un PC y un móvil. La instancia se retiró al terminar. La [dirección histórica y las capturas](docs/evidencias_hito5/aws/bd899b29/DESPLIEGUE.md) documentan ese ensayo. La IP quedó liberada y no debe reutilizarse.
>
> La próxima demostración está prevista para el **12 de enero de 2027, de 14:00 a 20:00 (hora peninsular española)**. Al recrear la EC2, la dirección puede cambiar. Se valida el certificado y se facilita la URL vigente durante la sesión. [Cómo se verifica el acceso](#versión-y-acceso).
<!-- disponibilidad-fin -->

<details>
<summary>Tecnologías, infraestructura y pruebas</summary>

<!-- Backend y persistencia -->
**Backend y persistencia**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Alembic](https://img.shields.io/badge/Alembic-Migrations-555555)
![JWT](https://img.shields.io/badge/JWT-Authentication-8A2BE2?logo=jsonwebtokens&logoColor=white)

<!-- Frontend -->
**Frontend**

![HTML5](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?logo=css&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![Nginx](https://img.shields.io/badge/Nginx-Reverse_Proxy-009639?logo=nginx&logoColor=white)

<!-- Cloud e infraestructura -->
**Cloud e infraestructura**

![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-IaC-844FBA?logo=terraform&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-Cloud-232F3E?logo=amazonwebservices&logoColor=white)
![GHCR](https://img.shields.io/badge/GHCR-Container_Registry-181717?logo=github&logoColor=white)
![Blue Green](https://img.shields.io/badge/Deployment-Blue--Green-2EA44F)
![Rollback](https://img.shields.io/badge/Rollback-Automatic-2EA44F)

<!-- Testing y calidad -->
**Pruebas y calidad de código**

![Pytest](https://img.shields.io/badge/pytest-Testing-0A9EDC?logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-Linting-D7FF64?logo=ruff&logoColor=black)
![Hadolint](https://img.shields.io/badge/Hadolint-Dockerfile-2496ED)

<!-- Observabilidad y rendimiento -->
**Observabilidad y rendimiento**

![Health Checks](https://img.shields.io/badge/Health-Checks-2EA44F)
![JSON Logs](https://img.shields.io/badge/Logging-JSON-2EA44F)
![Grafana k6](https://img.shields.io/badge/Grafana_k6-2.4.0-7D64FF?logo=k6&logoColor=white)
![Load Testing](https://img.shields.io/badge/Load-Testing-FF9900)

<!-- Seguridad -->
**Seguridad**

![Nginx](https://img.shields.io/badge/Nginx-HTTPS-009639?logo=nginx&logoColor=white)
![AWS IAM](https://img.shields.io/badge/AWS-IAM-FF9900)
![AWS SSM](https://img.shields.io/badge/AWS-Systems_Manager-FF9900)

</details>

**Entregas para evaluación:** [Hito 1](docs/hito1readme.md) - [Hito 2](docs/readme_hito2.md) · [Hito 3](docs/hito3readme.md) - [Hito 4](docs/readme_hito4.md) - [Hito 5](#hito-5---observabilidad-carga-y-entrega)

Esta portada recoge el Hito 5. Para probar la aplicación, crea una cuenta con datos ficticios y una contraseña exclusiva. Añade un vehículo y registra un cambio de aceite con 60 € en piezas y 30 € en mano de obra. Comprueba los 90 € en **Resumen** y abre **Historial** para consultar la intervención.

[Manual de uso](docs/README.md) - [Evidencias](docs/evidencias_hito5/README.md) - [Versiones publicadas](https://github.com/MercheLorenzo/MiGaraje/releases) - [Enunciado](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito5.md)

**Mercedes Lorenzo Aragón** - Máster Universitario en Ingeniería Informática - Universidad de Granada<br>
Cloud Computing: Fundamentos e Infraestructuras - Curso 2026-2027

[Arquitectura](#arquitectura) - [Ejecución local](#ejecución-local) - [Salud y registros](#salud-y-registros) - [Carga en AWS](#carga-en-aws) - [Despliegue](#despliegue) - [Versión y acceso](#versión-y-acceso) - [Entregas anteriores](#entregas-anteriores)

## Hito 5 - Observabilidad, carga y entrega

El 27 de diciembre de 2026, un cliente en Granada realizó **952 lecturas autenticadas sin fallos** contra el despliegue de Estocolmo. Los recuentos del Gateway y k6 coinciden en las cinco fases. Tras el estrés, el sistema volvió a los RPS de referencia con un usuario y el p95 quedó un 4,8 % por encima del inicial.

## Arquitectura

El navegador utiliza una sola dirección para el frontend y la API. Nginx termina TLS en la instancia EC2 y envía el tráfico al color activo. El Gateway verifica JWT, permisos y propiedad de los recursos antes de consultar los servicios internos.

```mermaid
flowchart TD
  C["Navegador o k6 externo"] -->|"HTTPS 443"| T["Nginx en EC2 - TLS"]
  T -->|"127.0.0.1:8081"| A["Proxy del color activo"]
  A -->|"blue 18081 o green 28081"| F["Frontend - Nginx en Docker"]
  F -->|"/api/ y sondas de salud"| G["Gateway - JWT y permisos"]
  G --> N["Notificaciones"]
  G --> P["Planificación"]
  G --> V["Vehículos"]
  G --> M["Mantenimiento"]
  G --> S["Estadísticas"]
  S -.-> V
  S -.-> M
  P -.-> V
  M -.-> V
  N -.-> P
  N -.-> V
  N -.->|"/internal/users"| G
  G --> D[("PostgreSQL 17 - cinco bases lógicas")]
  N --> D
  P --> D
  V --> D
  M --> D
```

| Componente | Responsabilidad | Base lógica |
|---|---|---|
| [Gateway](services/gateway-service/) | Cuentas, autenticación, permisos, API y administración | `migaraje_gateway` |
| [Vehículos](services/vehicles-service/) | Fichas y kilometraje | `migaraje_vehicles` |
| [Mantenimiento](services/maintenance-service/) | Intervenciones y costes | `migaraje_maintenance` |
| [Planificación](services/maintenance-planning-service/) | Reglas y tareas periódicas | `migaraje_planning` |
| [Notificaciones](services/notifications-service/) | Avisos y preferencias, correo opcional | `migaraje_notifications` |
| [Estadísticas](services/statistics-service/) | Agrega por HTTP datos de vehículos y mantenimientos | Sin base propia |

El [frontend](frontend/) usa HTML, CSS y JavaScript. Las flechas discontinuas representan consultas internas entre servicios. Notificaciones obtiene las cuentas del Gateway, los vehículos y las tareas para preparar los avisos. Estas consultas de negocio son independientes de las sondas de salud. [Fuente Mermaid](docs/architecture.mmd). En local se accede directamente al frontend de producción por el puerto 8081. El [catálogo de la API](docs/API_REST_SWAGGER.md) detalla operaciones y ejemplos. El [panel global](docs/ADMINISTRACION.md) está reservado a administradores.

## Ejecución local

En Windows abre Docker Desktop en modo Linux y PowerShell 5.1 o superior. Necesitas Git, `curl.exe`, Docker Compose con soporte para `--wait` y Python 3.11 o superior. El arranque local es independiente de AWS y de GitHub Actions. Comprueba que están libres los puertos 5432, 8000–8002, 8081 y 8090 y no hay otro Compose de MiGaraje ejecutándose. Para una copia nueva, desde una carpeta de trabajo, ejecuta lo siguiente.

```powershell
git clone https://github.com/MercheLorenzo/MiGaraje.git
Set-Location MiGaraje
docker compose version
@'
from pathlib import Path
import secrets
if not Path(".env").exists():
    text = Path(".env.example").read_text(encoding="utf-8")
    text = text.replace("change_me_locally", secrets.token_hex(24))
    text = text.replace("replace_with_a_random_64_character_secret", secrets.token_hex(32))
    text = text.replace("replace_with_a_different_random_64_character_secret", secrets.token_hex(32))
    with Path(".env").open("x", encoding="utf-8") as file:
        file.write(text)
'@ | python -X utf8 -
if ($LASTEXITCODE -ne 0) { throw "Revisa la configuración local" }
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Revisa Compose y .env" }
docker compose up -d --build --wait --wait-timeout 300 frontend-production
if ($LASTEXITCODE -ne 0) { throw "Comprueba docker compose ps -a y los logs" }
docker compose ps -a
```

La [plantilla de entorno](.env.example) contiene la configuración de PostgreSQL, JWT, la clave entre servicios y SMTP opcional. El bloque usa una misma contraseña aleatoria en las URL y en PostgreSQL y dos claves independientes. Conserva el `.env` y los secretos de las instalaciones que ya tengan datos. Nunca los publiques.

[Compose](compose.yaml) inicia PostgreSQL, crea las bases ausentes con `db-init` y ejecuta cinco tareas de migración con Alembic. Cada servicio con base propia espera a que termine su migración. Se esperan ocho contenedores saludables y las tareas de inicialización terminadas con código 0. Si es la primera vez, espera a que terminen las descargas. Utiliza la misma terminal para estas comprobaciones.

```powershell
$localUrl = "http://127.0.0.1:8081"
foreach ($ruta in @("/", "/health", "/health/live", "/health/ready", "/api/vehicles")) {
    $codigo = curl.exe -sS -o NUL -w "%{http_code}" "$localUrl$ruta"
    $esperado = if ($ruta -eq "/api/vehicles") { "401" } else { "200" }
    if ($LASTEXITCODE -ne 0 -or $codigo -ne $esperado) { throw "Revisa $ruta ($codigo)" }
    Write-Output "$ruta $codigo"
}
curl.exe -fsS "$localUrl/health/ready"
```

Se esperan cuatro respuestas 200 y un 401 sin sesión. La última consulta debe indicar `status=ok` y `database=ok`. Abre [la web local](http://127.0.0.1:8081/) o [Swagger del Gateway](http://127.0.0.1:8090/docs).

Crea los datos de ejemplo descritos al principio y vuelve a entrar. Comprueba que se mantienen el vehículo y el importe. Si falla el arranque, consulta [Docker y persistencia](docs/docker.md) antes de borrar volúmenes.

## Salud y registros

En las seis API, `/health/live` indica si responde el proceso. `/health` y `/health/ready` verifican además las dependencias definidas para cada sonda y devuelven 503 ante un fallo. Cinco servicios ejecutan `SELECT 1` en su base con un límite de 1,5 s. Estadísticas consulta en paralelo Vehículos y Mantenimiento en un máximo conjunto de 2 s. A través del frontend se comprueba la salud del Gateway y su base. Compose comprueba las seis API por separado.

Los seis servicios emiten [eventos JSON](docs/logs-json.md) por stdout con hora UTC, nivel, servicio y evento. En cada petición se registran método, plantilla de ruta, estado, duración y `request_id`. El Gateway propaga ese identificador a sus llamadas internas. Tras abrir **Mis vehículos**, consulta una muestra local.

```powershell
docker compose logs --since 5m --no-log-prefix --no-color gateway-service vehicles-service |
    Where-Object { $_ -match '^\s*\{' } |
    ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.route -in '/api/vehicles','/vehicles' } |
    Select-Object -Last 6 -Property service,route,status,duration_ms,request_id
```

[Salud y pruebas locales](docs/HITO5_OBSERVABILIDAD_K6.md) - [Contratos de observabilidad](tests/observability/) - [Pruebas por servicio](docs/testing.md)

### Pruebas y parada local

Con una cuenta sintética de rol usuario, un vehículo y un mantenimiento, ejecuta las pruebas de lectura de k6. Introduce las credenciales locales de esa cuenta al solicitarlas. Al terminar, revisa las cinco fases y el código de salida. Los resultados sin revisar se guardan en `tests/load/results/`, fuera de Git.

```powershell
python -X utf8 tests/load/local.py --docker --suite
if ($LASTEXITCODE -ne 0) { throw "Revisa el resumen de k6" }
docker compose down
```

La última orden conserva el volumen local de PostgreSQL. Como validación adicional, con Terraform 1.17.2 y Docker Compose puedes ejecutar los contratos de infraestructura sin credenciales AWS.

```powershell
python -X utf8 scripts/test_hito3_structure.py
python -X utf8 scripts/test_hito4.py --compose --terraform
python -X utf8 scripts/test_hito5.py
```

La [CI](.github/workflows/ci.yml) ejecuta las pruebas de los seis servicios, el frontend, los contratos de despliegue y la integración HTTP con PostgreSQL, además de construir las imágenes. Los escenarios de carga se ejecutan por separado.

## Carga en AWS

La medición se realizó desde un cliente externo sobre una EC2 `m7i-flex.large` en `eu-north-1a`, con el commit [`e04d410c0a05562efceb7c740c23772ed49c0b75`](https://github.com/MercheLorenzo/MiGaraje/commit/e04d410c0a05562efceb7c740c23772ed49c0b75). Cada iteración completa consulta vehículos y estadísticas, en ese orden. El juego de datos contiene una cuenta de prueba, un Toyota Corolla y una intervención de 90 €. El inicio de sesión queda fuera de las métricas de lectura.

| Fase | Usuarios | Lecturas | RPS | p95 (ms) | p99 (ms) | Fallos | 5xx | CPU media |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Smoke](docs/evidencias_hito5/aws/bd899b29/smoke-detalle.json) | 1 | 30 | 2,500 | 287,157 | 316,988 | 0 % | 0 % | 10,48 % |
| [Referencia](docs/evidencias_hito5/aws/bd899b29/baseline-detalle.json) | 1 | 76 | 2,533 | 176,010 | 186,020 | 0 % | 0 % | 22,66 % |
| [Carga](docs/evidencias_hito5/aws/bd899b29/load-detalle.json) | 3 | 336 | 7,467 | 188,650 | 224,978 | 0 % | 0 % | 20,75 % |
| [Estrés](docs/evidencias_hito5/aws/bd899b29/stress-detalle.json) | 6 | 434 | 14,467 | 233,848 | 482,165 | 0 % | 0 % | 32,62 % |
| [Recuperación](docs/evidencias_hito5/aws/bd899b29/recovery-detalle.json) | 1 | 76 | 2,533 | 184,484 | 222,267 | 0 % | 0 % | 16,68 % |

Los RPS se calculan dividiendo las lecturas entre los segundos programados de la fase. El denominador de cada tasa es el número de lecturas de esa fase. Los fallos incluyen errores de transporte, estados distintos de 200 y respuestas 200 con contenido inválido. El porcentaje de 5xx cuenta únicamente respuestas 500–599. Los percentiles miden duración HTTP en el cliente y la CPU media corresponde al host.

Al duplicar la concurrencia de tres a seis usuarios, el rendimiento subió un 94 % y el p99 se duplicó con creces. **No se observó saturación en el intervalo probado.** El máximo medido, 14,467 RPS, describe estas dos lecturas con seis usuarios. Queda por determinar la capacidad máxima.

Durante la recuperación se alcanzaron de nuevo 2,533 RPS. El p95 quedó un 4,8 % por encima de la referencia y el p99 un 19,5 %. Los ocho contenedores aparecieron sanos en las 57 muestras. Para investigar esas respuestas lentas convendría medir por separado los percentiles de vehículos y estadísticas.

La conmutación blue-green cambia la versión activa sobre una EC2 de capacidad fija. No se configuró escalado automático. El [informe completo](docs/evidencias_hito5/aws/bd899b29/README.md) enlaza tiempos UTC, consumo de memoria, salud, eventos JSON, errores por categoría y muestras por fase.

La [guía de k6](tests/load/README.md) cubre el uso local. Para medir el despliegue externo, completa primero los pasos 0-9 de la [guía de AWS](docs/HITO5_AWS.md). Usa un PC externo con Docker, el perfil de operación del laboratorio y la revisión desplegada de `main`. Comprueba saldo, URL y permisos. Reutiliza la cuenta sintética del paso 9.

```powershell
docker pull grafana/k6:2.4.0
python -X utf8 scripts/hito5.py check
if ($LASTEXITCODE -ne 0) { throw "Revisa HTTPS y la revisión" }
python -X utf8 scripts/hito5.py seed
if ($LASTEXITCODE -ne 0) { throw "Revisa la cuenta de demostración" }
$url = python -X utf8 scripts/hito5.py url
if ($LASTEXITCODE -ne 0) { throw "Comprueba la instancia y su IP" }
$cliente = Read-Host "Ubicacion aproximada del equipo externo"
python -X utf8 -u scripts/hito5.py load --confirm $url --client "$cliente" --minutes 15
```

La prueba se detiene ante problemas de autenticación o tres fallos consecutivos por usuario virtual. El smoke exige cero fallos. El umbral agregado del 10 % permite abortar tras los primeros cinco segundos. Los 15 minutos indican el margen disponible para empezar. Las cinco fases suman 147 segundos de carga programada. Comprueba el código de salida y revisa los resultados según los pasos 11 y 12 de la guía de AWS. La retirada de EC2 es independiente.

## Despliegue

El [registro del ensayo](docs/evidencias_hito5/aws/bd899b29/DESPLIEGUE.md) enlaza las ejecuciones, las comprobaciones móviles y la retirada. La siguiente secuencia resume el [procedimiento de AWS](docs/HITO5_AWS.md) para quien tenga permisos sobre el laboratorio.

1. **Infraestructura.** Revisa los créditos y el estado privado de S3 en Estocolmo. Prepara [Terraform](infra/terraform/cd/) con `python -X utf8 scripts/hito4.py prepare`, inicializa el backend y revisa el plan privado antes de aplicarlo. Verifica EC2, discos cifrados y Session Manager antes de activar la parte pública con `TF_VAR_h5_public=true`.
2. **Identidad y red.** Separa auditoría y entrega en los entornos de GitHub `h4-audit` y `production` limitados a main. La variable `H5_PUBLIC` debe coincidir con Terraform. Solo se admiten entradas públicas IPv4 por 443 para la aplicación y 80 para la validación del certificado. SSH, bases de datos y puertos de aplicación permanecen privados.
3. **Entrega.** La CI de un push correcto a `main` publica siete imágenes en GHCR. Con `H4_ENABLED=true`, [CD](.github/workflows/cd.yml) verifica el commit, exige un plan sin diferencias, comprueba los siete digests y despliega por SSM. [El despliegue](deploy/release.py) valida la candidata e intenta restaurar el tráfico a la versión anterior si falla la comprobación posterior y existe una versión previa. Las migraciones ya aplicadas permanecen.
4. **HTTPS.** Tras revisar y aceptar las condiciones de la autoridad certificadora, la persona operadora activa TLS con `python -X utf8 scripts/hito5.py enable --accept-le-tos`. Comprueba la cabecera `X-MiGaraje-Release`, los endpoints de salud y el acceso autenticado sin túnel. Vigila la renovación del certificado durante la evaluación.
5. **Cierre.** Después de verificar la versión final y terminar la evaluación, desactiva CD, retira la publicación, conserva la evidencia, desmonta el volumen, revoca las claves temporales y revisa el plan de destrucción. La retirada borra la base de la demo. Se conserva el backend S3.

[Guía completa de operación y retirada](docs/HITO5_AWS.md) - [Evidencia de la medición](docs/evidencias_hito5/aws/bd899b29/DESPLIEGUE.md)

## Versión y acceso

La versión de entrega se identifica mediante la etiqueta **`v1.0.0`** en [GitHub Releases](https://github.com/MercheLorenzo/MiGaraje/releases). La revisión que recibió la carga fue [`e04d410`](https://github.com/MercheLorenzo/MiGaraje/commit/e04d410c0a05562efceb7c740c23772ed49c0b75). Las [evidencias de rendimiento](docs/evidencias_hito5/aws/bd899b29/README.md) pertenecen a esa revisión y a las condiciones del ensayo del 27 de diciembre.

La URL de la demostración depende de la IPv4 pública asignada a la EC2 en cada apertura. Tras los pasos 0–9 de la [guía de AWS](docs/HITO5_AWS.md), la persona que opera el laboratorio comprueba desde PowerShell la versión desplegada y obtiene el enlace que se comparte durante la sesión.

```powershell
$entrega = git rev-parse 'v1.0.0^{commit}'
if ($LASTEXITCODE -ne 0) { throw "Comprueba la etiqueta publicada" }
$actual = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actual -ne $entrega) { throw "La revisión no coincide con la entrega" }
python -X utf8 scripts/hito5.py check
if ($LASTEXITCODE -ne 0) { throw "Revisa TLS, versión y salud" }
$url = python -X utf8 scripts/hito5.py url
if ($LASTEXITCODE -ne 0) { throw "Revisa la instancia actual" }
$url
```

La cabecera `X-MiGaraje-Release` debe contener el color activo y el SHA de la entrega. Con la cuenta sintética del paso 9 se comprueban también los vehículos y el resumen de gastos desde otra red. Al finalizar se retira la infraestructura. El enlace temporal deja de ser válido y la instalación local sigue disponible con sus propios datos.

## Entregas anteriores

| Hito | Alcance | Portada |
|---|---|---|
| 1 | Problema y arquitectura inicial | [Hito 1](docs/hito1readme.md) |
| 2 | Contenedores, microservicios y CI | [Hito 2](docs/readme_hito2.md) |
| 3 | Infraestructura como código y reconciliación | [Hito 3](docs/hito3readme.md) |
| 4 | Despliegue continuo, seguridad y blue-green | [Hito 4](docs/readme_hito4.md) |
