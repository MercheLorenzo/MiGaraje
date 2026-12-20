<p align="center">
  <img src="MiGaraje.png" width="160" alt="Logotipo de MiGaraje">
</p>

# MiGaraje · Gestión del mantenimiento de vehículos

[![MiGaraje CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml)
[![MiGaraje CD](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/cd.yml/badge.svg?branch=main)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/cd.yml)
[![Validación de Terraform](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml/badge.svg?branch=main)](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml)

MiGaraje reúne el historial de cada vehículo, los gastos de taller y las próximas revisiones. Permite programar tareas por fecha o kilometraje y consultar cuánto se ha invertido en cada coche.

**Mercedes Lorenzo Aragón** · Máster Universitario en Ingeniería Informática · Universidad de Granada
<br>Cloud Computing: Fundamentos e Infraestructuras · Curso 2026–2027

[Hito 4](#hito-4) · [Resultados](#resultados) · [Ejecución local](#ejecución-local) · [Arquitectura](#arquitectura) · [Pruebas](#pruebas) · [Entregas anteriores](#entregas-anteriores)

## Hito 4

**Despliegue continuo, reconciliación automatizada y seguridad**

[Enunciado de la asignatura](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito4.md) · [Memoria técnica](docs/HITO4.md) · [Capturas, informes y mediciones](docs/evidencias_hito4/README.md) · [Guía de reproducción](docs/HITO4_GUIA.md)

> **Estado del laboratorio.** El 17 de diciembre de 2026 se probaron dos versiones en AWS y se retiraron los 28 recursos gestionados por Terraform para este hito. El despliegue quedó desactivado con `H4_ENABLED=false`. Se conservó el bucket privado de S3 para el estado remoto. La aplicación se puede ejecutar [en local](#ejecución-local) sin tener una cuenta de AWS.

### Cómo se despliega una versión

Con el laboratorio activo, un `push` a `main` inicia [MiGaraje CI](.github/workflows/ci.yml). Tras superar las pruebas, CI publica siete imágenes en GitHub Container Registry (GHCR). [MiGaraje CD](.github/workflows/cd.yml) recibe el evento `workflow_run` y comprueba el origen de la ejecución, su resultado y el commit. El identificador de la versión se toma de `github.event.workflow_run.head_sha`.

```mermaid
flowchart TD
  A["CI correcta en main · 7 imágenes en GHCR"] --> B["trust · validar repositorio, evento y SHA"]
  B --> C{"audit · terraform plan -detailed-exitcode"}
  C -->|"1 · error o 2 · cambios"| D["Bloquear la entrega y revisar el plan"]
  C -->|"0 · sin cambios"| E["images · contrastar los 7 digests con CI"]
  E --> F["deploy · preparar candidata por SSM en EC2"]
  F --> G{"¿Candidata saludable?"}
  G -->|No| H["Descartar la candidata"]
  G -->|Sí| I["Conmutar Nginx y volver a comprobar"]
  I -->|Correcto| J["Confirmar la nueva versión"]
  I -->|Fallo| K["Restaurar la ruta anterior si existe"]
```

| Entregable | Implementación | Dónde comprobarlo |
|---|---|---|
| Despliegue automático e inmutable | EC2 descarga las imágenes por digest SHA-256. Dos proyectos Compose, `blue` y `green`, comparten PostgreSQL. Nginx cambia el tráfico tras validar la candidata. | [Compose de producción](deploy/compose.production.yaml) · [Sustitución y reversión](deploy/release.py) · [Primer despliegue](docs/evidencias_hito4/run-50131099170.md) |
| Auditoría previa | `audit` compara la infraestructura con el código. Una diferencia bloquea `images` y `deploy`. La corrección del laboratorio se revisó y aplicó por separado. | [Lógica del pipeline](deploy/pipeline.py) · [Auditoría bloqueada](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692226194) |
| Seguridad y secretos | Entornos `h4-audit` y `production` restringidos a `main`. GitHub Secrets, roles IAM separados y sesiones temporales mediante STS. El despliegue utiliza Systems Manager (SSM), sin SSH ni puertos de entrada abiertos. | [Políticas IAM](infra/terraform/cd/iam.tf) · [Documento SSM](infra/terraform/cd/ssm.tf) · [Controles y límites](docs/HITO4.md#5-identidad-secretos-y-permisos) |
| Residencia europea | EC2 y dos discos EBS cifrados en `eu-north-1a`, Estocolmo, Suecia. El estado de Terraform se guarda por separado en S3 en `eu-north-1`. | [Región y almacenamiento](infra/terraform/cd/main.tf) · [Comprobaciones en AWS](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170/job/154578400645) · [Responsabilidad compartida y RGPD](docs/HITO4.md#6-residencia-europea-y-protección-de-datos) |

La residencia de los datos de la aplicación en la UE es el aspecto de protección de datos verificado en la práctica. La memoria detalla las limitaciones de conservación, acceso y uso de servicios externos.

## Resultados

La [PR #38](https://github.com/MercheLorenzo/MiGaraje/pull/38) incorporó CD. La [PR #39](https://github.com/MercheLorenzo/MiGaraje/pull/39) cambió la etiqueta de combustible de `hybrid` a «Híbrido», lo que permitió reconocer la nueva versión en el navegador.

| Prueba | Resultado observado | Ejecución |
|---|---|---|
| Primer despliegue | `0939763` quedó activo en `blue`. Se validaron el HTML, los siete contenedores de aplicación, el Gateway y el acceso a la base de datos. | [CI 50130521564](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50130521564) · [CD 50131099170](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50131099170) |
| Actualización | `3f75198` pasó a `green`. El Toyota Corolla de la cuenta de demostración conservó el cambio de aceite de **90,00 €**. | [CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) · [Intento 1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1) |
| Deriva controlada | Una modificación manual de `DriftDemo` produjo el código `2`. Se omitieron `images` y `deploy`. La versión `green` siguió respondiendo. | [Intento 2](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/2) |
| Reconciliación | Se restauró la etiqueta declarada en Terraform. El plan devolvió `0` y CD activó `blue`. | [Intento 3](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/3) |
| Reversión automática | Una sonda falló deliberadamente tras la conmutación. El trabajo `deploy` marcó el intento como fallido y `ROLLBACK_OK` confirmó la vuelta a `blue`. | [Intento 4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/4) |
| Recuperación | Con la simulación desactivada, los cuatro trabajos finalizaron correctamente y `green` superó las comprobaciones. | [Intento 5](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/5) |

Los cinco intentos de [CD 50159538075](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075) utilizaron el mismo commit. Los fallos de los intentos 2 y 4 fueron deliberados y prueban controles distintos. La reversión recuperó el entorno anterior con la misma versión de código.

### Disponibilidad observada

El [monitor](scripts/hito4.py) consultó `/health/ready` a través del túnel SSM aproximadamente cada medio segundo. La cabecera `X-MiGaraje-Release` indica el color y el commit que sirvieron cada respuesta.

| Ensayo | Ventana | Muestras | Errores observados | Petición más lenta |
|---|---:|---:|---:|---:|
| Actualización `blue → green` | 600 s | 1.199 | 0 | 656 ms |
| Reversión `blue → green → blue` | 420 s | 839 | 0 | 594 ms |

El muestreo puede pasar por alto interrupciones entre peticiones. La instancia, el proxy y PostgreSQL son puntos únicos de fallo. La reversión restaura el tráfico y los contenedores, pero las migraciones de base de datos ya aplicadas permanecen.

**[Consultar las capturas, los informes por intento y la retirada del laboratorio](docs/evidencias_hito4/README.md)**

## Ejecución local

Se necesitan Git y Docker con Docker Compose v2 o posterior. Si ya tienes una copia del proyecto, abre su carpeta y conserva el archivo `.env` existente.

```powershell
git clone https://github.com/MercheLorenzo/MiGaraje.git
Set-Location MiGaraje
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

En una instalación nueva, sustituye `change_me_locally` por la misma contraseña en `POSTGRES_PASSWORD` y en todas las URL de PostgreSQL. Usa dos valores aleatorios distintos para `JWT_SECRET` e `INTERNAL_API_KEY`. Puedes dejar SMTP sin configurar. Mantén `.env` fuera de Git.

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
curl.exe -fsS http://localhost:8081/health/ready
```

Abre [MiGaraje](http://localhost:8081), crea una cuenta de prueba y registra un vehículo. La [documentación interactiva del Gateway](http://localhost:8090/docs) permite consultar la API. Para detener la aplicación conservando los datos, utiliza `docker compose down`. La opción `-v` elimina los volúmenes del proyecto.

[Instalación y uso](docs/README.md) · [Variables de ejemplo](.env.example) · [Docker y persistencia](docs/docker.md) · [Frontend](docs/frontend.md)

## Arquitectura

La interfaz utiliza HTML, CSS y JavaScript. Cinco de los seis servicios de Python y FastAPI guardan datos en PostgreSQL 17 y aplican sus migraciones con Alembic. Estadísticas obtiene la información por HTTP.

El navegador utiliza la API del Gateway a través de Nginx. El Gateway autentica mediante JWT y comprueba los permisos y la propiedad de los recursos. Los servicios internos se comunican mediante HTTP en la red de Docker.

| Componente | Puerto del servicio | Responsabilidad |
|---|---:|---|
| [Gateway](services/gateway-service/) | 8090 | Cuentas, sesiones, autorización por roles y acceso a la API |
| [Vehículos](services/vehicles-service/) | 8000 | Ficha, kilometraje y datos de cada vehículo |
| [Mantenimiento](services/maintenance-service/) | 8001 | Intervenciones, materiales, mano de obra y coste total |
| [Planificación](services/maintenance-planning-service/) | 8002 | Reglas, tareas y vencimientos por fecha o kilometraje |
| [Estadísticas](services/statistics-service/) | 8003 | Gastos mensuales, categorías y comparativas por vehículo |
| [Notificaciones](services/notifications-service/) | 8004 | Avisos, preferencias y correo opcional |
| [Frontend](frontend/) | 8081 en local | Web con Nginx. El servidor de desarrollo utiliza el puerto 8080. |
| [PostgreSQL 17](deploy/compose.db.yaml) | 5432 | Cinco bases lógicas. Estadísticas consulta los servicios sin base propia. |

La interfaz incluye calendario, exportaciones a CSV, JSON e ICS y un [panel de administración de solo lectura](docs/ADMINISTRACION.md). El [catálogo REST](docs/API_REST_SWAGGER.md) detalla las operaciones, los permisos y los ejemplos de Swagger.

<details>
<summary>Ver las rutas de la API y las comprobaciones de permisos</summary>

| Recurso | Operaciones de ejemplo |
|---|---|
| Cuenta | `POST /api/auth/register`, `POST /api/auth/login` y `GET /api/auth/me` |
| Vehículos e intervenciones | `GET /api/vehicles`, `POST /api/maintenances` |
| Reglas y tareas | `POST /api/rules/{rule_id}/generate`, `PATCH /api/tasks/{task_id}/complete` |
| Gastos y avisos | `GET /api/statistics/summary`, `GET /api/notifications` |
| Administración | `GET /api/admin/overview`, restringido al rol `admin` |
| Salud | `GET /health/live` y `GET /health/ready` |

Sin sesión, `GET /api/auth/me` devuelve HTTP 401. Una cuenta autenticada sin permisos administrativos recibe 403 al acceder al panel restringido.

</details>

## Pruebas

La [CI del segundo despliegue](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) completó 30 trabajos. Incluye pytest y Ruff en los seis servicios, Hadolint, construcción de imágenes, comprobaciones del frontend, [pruebas HTTP con PostgreSQL](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604584) y [validación de H4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996/job/154676604037). La publicación en GHCR requiere superar los controles previos.

Para comprobar la infraestructura y los contratos desde la raíz con Python 3.11 o 3.12, Terraform 1.17.2 y Compose, sin credenciales AWS, ejecuta lo siguiente.

```powershell
python -X utf8 scripts/test_hito3_structure.py
python -X utf8 scripts/test_hito4.py --compose --terraform
terraform fmt -check -recursive infra/terraform
```

[Pruebas por servicio](docs/testing.md) · [Integración continua](docs/ci.md) · [Sondas de salud](docs/health-checks.md) · [Convención de commits](docs/COMMIT_CONVENTION.md)

## Entregas anteriores

| Hito | Alcance | Documentación |
|---|---|---|
| 1 | Problema, propuesta de valor y arquitectura inicial | [README del Hito 1](docs/hito1readme.md) |
| 2 | Contenedores, microservicios, entorno local y CI | [README del Hito 2](docs/readme_hito2.md) |
| 3 | Infraestructura como código, bloqueo del estado, deriva y retirada de 20 recursos | [Portada de la versión v0.3.0](https://github.com/MercheLorenzo/MiGaraje/blob/v0.3.0/README.md) · [Memoria con capturas](docs/HITO3.md) · [Guía Terraform](infra/terraform/aws/README.md) |
