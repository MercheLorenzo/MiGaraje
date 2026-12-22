<p align="center">
  <img src="MiGaraje.png" alt="Logo de MiGaraje" width="160">
</p>

# MiGaraje - Gestión inteligente del mantenimiento de vehículos

[![MiGaraje CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml/badge.svg)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml)
[![MiGaraje CD](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/cd.yml/badge.svg)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/cd.yml)
[![Terraform CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml/badge.svg)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-IaC-844FBA?logo=terraform&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-Cloud-232F3E?logo=amazonwebservices&logoColor=white)

> **Versiones anteriores para evaluación:** [README del Hito 1](docs/hito1readme.md) y [README del Hito 2](docs/readme_hito2.md). La [memoria del Hito 3](docs/HITO3.md) conserva sus evidencias. Esta portada describe el **Hito 4**. Se conservan las entregas previas para facilitar su revisión por la profesora.

**MiGaraje** reúne en un solo lugar el historial de cada vehículo, los gastos de taller y las próximas revisiones. Permite consultar cuándo se hizo el último cambio de aceite, programar el siguiente por fecha o kilometraje y comparar el gasto entre vehículos.

**Mercedes Lorenzo Aragón** - Máster Universitario en Ingeniería Informática, Universidad de Granada<br>
Cloud Computing: Fundamentos e Infraestructuras - Curso 2026–2027

[Hito 4](#hito-4) - [Resultados](#resultados-en-aws) - [Uso local](#ejecución-local) - [Funcionalidades](#funcionalidades) - [Arquitectura](#arquitectura) - [Pruebas](#pruebas) - [Entregas anteriores](#entregas-anteriores)

## Hito 4

**Despliegue continuo, reconciliación automatizada y seguridad en AWS**

[Enunciado](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito4.md) - [Memoria técnica](docs/HITO4.md) - [Capturas e informes](docs/evidencias_hito4/README.md) - [Guía de revisión y reproducción](docs/HITO4_GUIA.md)

> **Estado del laboratorio.** El 17 de diciembre de 2026 se desplegaron dos versiones en AWS. Al terminar las pruebas se desactivó CD con `H4_ENABLED=false` y se [retiraron los 28 recursos temporales](docs/evidencias_hito4/retirada/README.md). Se conservó el bucket privado de S3 para el estado de Terraform. Se puede [usar MiGaraje en local](#ejecución-local) y [revisar las evidencias](docs/evidencias_hito4/README.md) sin activar AWS.

### Cómo se despliega un cambio

Con el laboratorio activo, un `push` a `main` inicia [MiGaraje CI](.github/workflows/ci.yml). Si supera las comprobaciones, CI publica en GitHub Container Registry (GHCR) las imágenes de los seis microservicios y el frontend. [MiGaraje CD](.github/workflows/cd.yml) recibe el evento `workflow_run`, comprueba el origen de la ejecución y toma la versión de `github.event.workflow_run.head_sha`.

| Entregable | Implementación | Evidencia |
|---|---|---|
| Despliegue automático e inmutable | CD contrasta los siete digests SHA-256 con los publicados por CI. La EC2 descarga las imágenes [por digest](deploy/compose.production.yaml). Nginx cambia el tráfico entre `blue` y `green` tras comprobar la salud de la candidata. | [Primer despliegue](docs/evidencias_hito4/primer-despliegue/README.md) y [actualización](docs/evidencias_hito4/blue-green-y-deriva/README.md) |
| Auditoría previa de la infraestructura | El trabajo `audit` ejecuta [`terraform plan -detailed-exitcode`](deploy/pipeline.py). Solo el código `0` permite continuar. Los códigos `1` y `2` detienen la entrega. | [Bloqueo por deriva](docs/evidencias_hito4/run-50159538075-intento2-drift.md) y [reconciliación](docs/evidencias_hito4/reconciliacion/README.md) |
| Seguridad y secretos | GitHub Secrets en los entornos `h4-audit` y `production`, restringidos a `main`. Cada uno asume un [rol IAM](infra/terraform/cd/iam.tf) con permisos distintos. [Systems Manager](infra/terraform/cd/ssm.tf) permite desplegar sin SSH ni puertos de entrada abiertos. | [Identidades y permisos](docs/HITO4.md#5-identidad-secretos-y-permisos) y [entornos de GitHub](docs/evidencias_hito4/primer-despliegue/15-entornos-github.png) |
| Gobernanza y residencia europea | [Terraform](infra/terraform/cd/main.tf) sitúa la EC2 y los dos volúmenes EBS cifrados en `eu-north-1a`, Estocolmo, Suecia. El estado remoto se almacena en S3 en `eu-north-1`. | [Auditoría regional](docs/evidencias_hito4/primer-despliegue/01-auditoria.webp) y [responsabilidad compartida y alcance del RGPD](docs/HITO4.md#6-residencia-europea-y-protección-de-datos) |

<details>
<summary>Ver las decisiones del flujo de CD y la recuperación ante fallos</summary>

```mermaid
flowchart TD
  A["CI finalizada en main"] --> B{"trust · ¿origen, resultado y SHA válidos con CD activo?"}
  B -->|No| C["Sin despliegue"]
  B -->|Sí| D{"audit · ¿plan 0 y controles de AWS correctos?"}
  D -->|No| C
  D -->|Sí| E{"images · ¿coinciden los siete digests?"}
  E -->|No| C
  E -->|Sí| F["deploy · preparar candidata por SSM"]
  F --> G{"¿Candidata saludable?"}
  G -->|No| H["Descartar candidata"]
  G -->|Sí| I["Conmutar Nginx y repetir las sondas"]
  I -->|Correcto| J["Confirmar la versión y detener la anterior"]
  I -->|Fallo| K["Restaurar la ruta anterior si existe"]
```

El [programa de despliegue](deploy/release.py) conserva el entorno anterior mientras valida el nuevo. La reversión restaura el tráfico y los contenedores. Las migraciones ya aplicadas a PostgreSQL permanecen, por lo que los cambios de esquema deben ser compatibles con ambas versiones.

</details>

## Resultados en AWS

La [PR #38](https://github.com/MercheLorenzo/MiGaraje/pull/38) incorporó CD. La [PR #39](https://github.com/MercheLorenzo/MiGaraje/pull/39) cambió la etiqueta de combustible de `hybrid` a «Híbrido». Este cambio visible permitió comprobar desde el navegador qué versión respondía y si se conservaban los datos.

| Prueba | Resultado observado | GitHub Actions |
|---|---|---|
| Primer despliegue | El commit `0939763` quedó activo en `blue`. Se validaron el HTML, los siete servicios, el acceso a PostgreSQL y el rechazo de una petición anónima. | [CI](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50130521564) - [CD](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170) |
| Actualización | El commit `3f75198` pasó a `green`. Se conservó el historial del vehículo de prueba. | [CI](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) - [Intento 1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1) |
| Deriva controlada | Una modificación manual de la etiqueta `DriftDemo` produjo el código `2`. Falló `audit` y se omitieron `images` y `deploy`. La aplicación siguió en `green`. | [Intento 2](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/2) |
| Reconciliación | Tras revisar y aplicar la corrección por separado, el plan devolvió `0`. CD activó `blue`. | [Intento 3](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/3) |
| Reversión automática | Se provocó un fallo de validación tras conmutar a `green`. El trabajo `deploy` falló y [`ROLLBACK_OK`](docs/evidencias_hito4/rollback/README.md) confirmó el retorno a `blue`. | [Intento 4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/4) |
| Recuperación | Tras desactivar la simulación, los cuatro trabajos finalizaron correctamente y `green` volvió a servir la aplicación. | [Intento 5](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/5) |

Los [cinco intentos del segundo CD](docs/evidencias_hito4/README.md#ejecuciones-vinculadas) usaron el mismo commit. Los fallos de los intentos 2 y 4 fueron deliberados. El segundo comprobó el bloqueo previo al despliegue y el cuarto comprobó la recuperación del entorno anterior con la misma versión de código.

### Disponibilidad y persistencia

El [monitor](scripts/hito4.py) consultó `/health/ready` a través del túnel SSM aproximadamente cada medio segundo. La cabecera `X-MiGaraje-Release` identifica el color y el commit que atendieron cada petición.

| Medición | Ventana | Muestras | Errores observados | Petición más lenta |
|---|---:|---:|---:|---:|
| [Actualización de blue a green](docs/evidencias_hito4/monitor-blue-green.txt) | 600 s | 1.199 | 0 | 656 ms |
| [Reversión de blue a green y vuelta a blue](docs/evidencias_hito4/monitor-rollback.txt) | 420 s | 839 | 0 | 594 ms |

El muestreo puede pasar por alto interrupciones entre peticiones. La instancia, el proxy y PostgreSQL son puntos únicos de fallo.

La cuenta **Usuario Demo Hito 4** conservó el [Toyota Corolla de 2022 con 45.000 km](docs/evidencias_hito4/blue-green-y-deriva/04-corolla.png) y el [cambio de aceite de 90,00 €](docs/evidencias_hito4/primer-despliegue/08-historial.webp) durante la actualización, la reversión y la recuperación. El volumen de datos se eliminó al retirar el laboratorio.

![Resumen de la cuenta de demostración tras la recuperación con un vehículo y un cambio de aceite de 90,00 €](docs/evidencias_hito4/recuperacion/04-resumen.png)

## Ejecución local

Se necesitan Git y Docker con Docker Compose v2 o posterior y contenedores Linux. Para una instalación nueva en PowerShell, descarga el proyecto y prepara la configuración privada. Si ya tienes una copia, abre su carpeta y conserva el archivo `.env` existente.

```powershell
git clone https://github.com/MercheLorenzo/MiGaraje.git
Set-Location MiGaraje
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

En una instalación nueva, sustituye `change_me_locally` por la misma contraseña en `POSTGRES_PASSWORD` y en todas las URL de PostgreSQL. Asigna a `JWT_SECRET` e `INTERNAL_API_KEY` dos valores aleatorios largos, distintos entre sí y de la contraseña. SMTP es opcional. Mantén `.env` fuera de Git.

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
curl.exe -fsS http://localhost:8081/health/ready
```

Abre [MiGaraje](http://localhost:8081), elige **Crear cuenta**, registra un vehículo y añade una intervención. Puedes consultar la API desde [Swagger del Gateway](http://localhost:8090/docs). Para detener los contenedores conservando el volumen de datos, utiliza `docker compose down`. La opción `-v` elimina los volúmenes del proyecto.

[Guía de instalación y uso](docs/README.md) - [Configuración de ejemplo](.env.example) - [Docker y persistencia](docs/docker.md) - [Frontend](docs/frontend.md)

## Funcionalidades

| Área | Qué permite hacer |
|---|---|
| Cuenta y garaje | Crear una cuenta, editar el perfil, cambiar la contraseña y gestionar los vehículos de cada propietario. |
| Mantenimientos | Registrar fecha, kilómetros, taller, piezas y mano de obra. Consultar el historial y filtrar los gastos. |
| Planificación | Definir reglas por días, meses o kilómetros, generar tareas y consultar las revisiones próximas y vencidas en el calendario. |
| Estadísticas y avisos | Comparar gastos por mes, categoría o vehículo. Recibir avisos internos y, si se configura SMTP, por correo. |
| Exportaciones | Descargar el garaje en JSON, el historial en CSV y las citas del calendario en ICS. |
| Administración | Consultar usuarios, vehículos, intervenciones e indicadores globales en un [panel de solo lectura](docs/ADMINISTRACION.md) reservado al rol `admin`. |

## Arquitectura

La interfaz utiliza HTML, CSS y JavaScript. En el frontend de producción, Nginx reenvía las peticiones al Gateway, que comprueba la sesión JWT, los permisos y la propiedad de los recursos. Los seis microservicios usan Python y FastAPI. Cinco guardan sus datos en bases lógicas de PostgreSQL 17 y aplican migraciones con Alembic. Estadísticas consulta los servicios de vehículos y mantenimientos por HTTP.

| Componente | Puerto | Responsabilidad |
|---|---:|---|
| [Frontend](frontend/) | 8081 / 8080 | Web con Nginx / servidor de desarrollo opcional |
| [Gateway](services/gateway-service/) | 8090 | Cuentas, autenticación, permisos y API de usuario |
| [Vehículos](services/vehicles-service/) | 8000 | Ficha y kilometraje |
| [Mantenimiento](services/maintenance-service/) | 8001 | Intervenciones y costes |
| [Planificación](services/maintenance-planning-service/) | 8002 | Reglas, tareas y vencimientos |
| [Estadísticas](services/statistics-service/) | 8003 | Gastos y comparativas |
| [Notificaciones](services/notifications-service/) | 8004 | Avisos, preferencias y correo opcional |
| [PostgreSQL](deploy/compose.db.yaml) | 5432 | Persistencia de los cinco servicios con base de datos |

En el [Compose local](compose.yaml), los puertos 8003 y 8004 son internos. En AWS, el acceso a la web se realizó mediante un túnel de Systems Manager hasta `127.0.0.1:8081` en la instancia.

<details>
<summary>Ver las conexiones entre servicios y ejemplos de la API</summary>

```mermaid
flowchart TD
  F["Navegador y Nginx"] --> G["Gateway · JWT y permisos"]
  G --> V["Vehículos"]
  G --> M["Mantenimiento"]
  G --> P["Planificación"]
  G --> S["Estadísticas"]
  G --> N["Notificaciones"]
  S --> V
  S --> M
  G --> D[("PostgreSQL 17")]
  V --> D
  M --> D
  P --> D
  N --> D
```

El diagrama resume las consultas del Gateway y la persistencia de los servicios. El [catálogo REST](docs/API_REST_SWAGGER.md) recoge las operaciones, los parámetros y los ejemplos completos.

| Recurso | Operaciones de ejemplo |
|---|---|
| Cuenta | `POST /api/auth/register`, `POST /api/auth/login` y `GET /api/auth/me` |
| Vehículos e intervenciones | `GET /api/vehicles` y `POST /api/maintenances` |
| Reglas y tareas | `POST /api/rules/{rule_id}/generate` y `PATCH /api/tasks/{task_id}/complete` |
| Gastos y avisos | `GET /api/statistics/summary` y `GET /api/notifications` |
| Administración | `GET /api/admin/overview` |
| Salud | `GET /health/live` y `GET /health/ready` |

Sin sesión, `GET /api/auth/me` devuelve HTTP 401. Una cuenta autenticada sin permisos administrativos recibe HTTP 403 al consultar la API de administración.

</details>

## Pruebas

La [CI del segundo despliegue](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) completó 30 trabajos. Incluyó pytest y Ruff en los seis servicios, Hadolint, construcción de imágenes, comprobaciones del frontend, [integración HTTP con PostgreSQL](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604584), [validación del Hito 4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604037) y publicación de siete imágenes.

Para repetir las comprobaciones de infraestructura y despliegue sin credenciales AWS, ejecuta desde la raíz con Python 3.11 o 3.12, Terraform 1.17.2 y Compose.

```powershell
python -X utf8 scripts/test_hito3_structure.py
python -X utf8 scripts/test_hito4.py --compose --terraform
terraform fmt -check -recursive infra/terraform
```

Las dos baterías contienen 7 y 24 pruebas respectivamente. El [ensayo de eventos](docs/evidencias_hito4/exclusiones/README.md) comprueba por separado la condición de CD con once escenarios locales, incluida una CI fallida.

[Pruebas por servicio](docs/testing.md) - [Integración continua](docs/ci.md) - [Checks de salud](docs/health-checks.md) - [API REST y Swagger](docs/API_REST_SWAGGER.md) - [Convención de commits](docs/COMMIT_CONVENTION.md)

## Entregas anteriores

| Hito | Alcance | Documentación |
|---|---|---|
| 1 | Problema, propuesta de valor y arquitectura inicial | [README del Hito 1](docs/hito1readme.md) |
| 2 | Contenedores, microservicios iniciales, pruebas y CI | [README del Hito 2](docs/readme_hito2.md) |
| 3 | Infraestructura como código, bloqueo del estado, deriva, reconciliación y retirada de 20 recursos | [Portada de la versión v0.3.0](https://github.com/MercheLorenzo/MiGaraje/blob/v0.3.0/README.md) - [Memoria con capturas](docs/HITO3.md) - [Guía Terraform](infra/terraform/aws/README.md) |
