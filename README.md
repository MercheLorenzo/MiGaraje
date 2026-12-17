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

<p align="center">
  <img src="MiGaraje.png" alt="Logo de MiGaraje" width="190">
</p>

**Autora:** Mercedes Lorenzo Aragón  
**Asignatura:** Cloud Computing: Fundamentos e Infraestructuras  
**Titulación:** Máster Universitario en Ingeniería Informática  
**Curso:** 2026–2027 · **Universidad:** Universidad de Granada (UGR)

## Hito 4. Despliegue continuo en AWS

La [memoria técnica](docs/HITO4.md) explica los siete issues de la entrega. La [guía de ejecución](docs/HITO4_GUIA.md) incluye preparación, pruebas, diagnóstico y limpieza. El [registro de evidencias](docs/evidencias_hito4/README.md) distingue la validación local de las demostraciones que requieren la cuenta de AWS.

Un push a `main` que supera [MiGaraje CI](.github/workflows/ci.yml) puede activar [MiGaraje CD](.github/workflows/cd.yml). La auditoría bloquea las diferencias de infraestructura antes de comprobar los siete digests de GHCR. El despliegue usa SSM y dos versiones de la aplicación en una EC2. El tráfico pasa a la candidata después de validar su salud.

El laboratorio usa [Terraform para H4](infra/terraform/cd/main.tf) en Estocolmo con un estado S3 distinto del anterior. La variable de repositorio `H4_ENABLED` permite desactivar CD mientras la infraestructura temporal está retirada.

## Índice

1. [Descripción y evolución](#1-descripción-y-evolución)
2. [Funcionalidades de MiGaraje](#2-funcionalidades-de-migaraje)
3. [Arquitectura de microservicios](#3-arquitectura-de-microservicios)
4. [API REST y permisos](#4-api-rest-y-permisos)
5. [Tecnologías y ejecución local](#5-tecnologías-y-ejecución-local)
6. [Hito 3: infraestructura como código en AWS](#6-hito-3-infraestructura-como-código-en-aws)
7. [Verificación e integración continua](#7-verificación-e-integración-continua)
8. [Documentación y referencias](#8-documentación-y-referencias)

---

## 1. Descripción y evolución

**MiGaraje** centraliza los vehículos personales, sus mantenimientos, el historial y los costes de intervención, las reglas de revisiones futuras y las notificaciones. Se desarrolla con una arquitectura **cloud native**, seis microservicios Python/FastAPI, interfaz web adaptable y PostgreSQL.

La evolución se documenta sin sobrescribir las entregas anteriores:

| Entrega | Alcance | Documentación histórica |
|---|---|---|
| **Hito 1** | Definición del problema, requisitos y arquitectura inicial | [README Hito 1](docs/hito1readme.md) |
| **Hito 2** | Microservicios iniciales, Docker Compose, pruebas y CI/GHCR | [README Hito 2 (versión conservada de `main`)](docs/readme_hito2.md) |
| **Hito 3** | Terraform en AWS, estado remoto S3, drift, reconciliación y `destroy` | [Memoria Hito 3 con capturas](docs/HITO3.md) y [Guía técnica Terraform](infra/terraform/aws/README.md) |
| **Hito 4** | CD tras CI, control de deriva, actualizaciones inmutables, IAM y residencia en la UE | [Memoria](docs/HITO4.md) y [evidencias](docs/evidencias_hito4/README.md) |

**Estado al finalizar el Hito 3:** la infraestructura temporal desplegada para el Hito 3 fue **destruida controladamente** tras las pruebas (`20 destroyed`). La instancia EC2 y el volumen EBS de laboratorio ya no están activos. Se mantiene **únicamente el bucket privado S3 del backend**, fuera de esos 20 recursos, para reutilizarlo en los hitos siguientes. En consecuencia, no se ofrece ahora una URL pública de AWS: la demostración puede reproducirse mediante Terraform.

## 2. Funcionalidades de MiGaraje

| Área | Funcionalidad implementada |
|---|---|
| **Usuarios** | Registro, inicio de sesión con JWT, perfil y cambio de contraseña con invalidación de sesiones anteriores |
| **Vehículos** | Alta, listado, edición, borrado, kilometraje, atributos y notas, con datos aislados por propietario |
| **Mantenimientos** | Historial de intervenciones, fechas, taller, piezas, costes de material y mano de obra |
| **Planificación** | Reglas por días, meses o kilómetros, creación y finalización de tareas, y clasificación por vencimiento |
| **Estadísticas** | Resúmenes, gastos mensuales, categorías y comparativas por vehículo |
| **Notificaciones** | Avisos internos, estado leído/no leído, preferencias y correo opcional mediante SMTP |
| **Frontend** | Aplicación responsive con modos claro/oscuro, vistas de vehículos, tareas, histórico, calendario y estadísticas |
| **Administración** | Panel **solo lectura** para cuentas con rol `admin`: usuarios, vehículos por propietario, mantenimientos y estadísticas globales, y filtros y acceso restringido por RBAC |
| **Exportaciones** | Descargas locales CSV, JSON e ICS donde corresponda |

El panel administrativo **no permite modificar ni eliminar los registros de otros usuarios**. Sus permisos se comprueban en el gateway. Véase [Administración](docs/ADMINISTRACION.md).

## 3. Arquitectura de microservicios

| Componente | Puerto | Responsabilidad |
|---|---:|---|
| `vehicles-service` | 8000 | CRUD de vehículos |
| `maintenance-service` | 8001 | Intervenciones e historial de gastos |
| `maintenance-planning-service` | 8002 | Reglas, tareas y vencimientos |
| `statistics-service` | 8003 | Consultas y agregaciones estadísticas |
| `notifications-service` | 8004 | Avisos y preferencias, con correo opcional |
| `gateway-service` | 8090 | Autenticación JWT, autorización, propiedad de recursos y API pública |
| `frontend` | 8080 | Interfaz de desarrollo |
| `frontend-production` | 8081 | Interfaz publicada localmente por Nginx |
| `db` | 5432 | PostgreSQL 17, con cinco bases de datos lógicas |

El navegador se comunica principalmente con el **Gateway** a través de `/api/`. Los microservicios de negocio se comunican mediante la red de Docker y una clave interna, sin exponerla al navegador. El gateway aplica permisos a cada usuario y a la administración. Las bases de datos lógicas (`migaraje_vehicles`, `migaraje_maintenance`, `migaraje_planning`, `migaraje_gateway` y `migaraje_notifications`) comparten un PostgreSQL pero separan la persistencia por contexto.

```mermaid
flowchart TD
  U[Usuario / Administrador] --> F[Frontend HTML, CSS y JavaScript]
  F --> G[API Gateway: JWT + RBAC]
  G --> V[Vehículos]
  G --> M[Mantenimientos]
  G --> P[Planificación]
  G --> S[Estadísticas]
  G --> N[Notificaciones]
  V --> DB[(PostgreSQL 17)]
  M --> DB
  P --> DB
  G --> DB
  N --> DB
  S --> V
  S --> M
```

La arquitectura real, variables, Dockerfiles, migraciones Alembic y pruebas están descritos en [Docker](docs/docker.md), [API REST](docs/API_REST_SWAGGER.md) y [documentación general](docs/README.md).

## 4. API REST y permisos

**Puntos de acceso locales:** frontend `http://localhost:8081` y Swagger del gateway `http://localhost:8090/docs`. Swagger permite registrar una cuenta, obtener un token JWT y probar las rutas protegidas. La API principal expone:

| Grupo | Rutas principales del gateway |
|---|---|
| Autenticación | `POST /api/auth/register`, `POST /api/auth/login`, `GET/PUT /api/auth/me`, `POST /api/auth/change-password` |
| Vehículos | `GET/POST /api/vehicles`, `GET/PUT/DELETE /api/vehicles/{vehicle_id}` |
| Mantenimientos | `GET/POST /api/maintenances`, `GET/PUT/DELETE /api/maintenances/{record_id}` |
| Reglas | `GET/POST /api/rules`, `GET/PUT/DELETE /api/rules/{record_id}`, `POST /api/rules/{rule_id}/generate` |
| Tareas | `GET/POST /api/tasks`, `GET/PUT/DELETE /api/tasks/{record_id}`, `PATCH /api/tasks/{task_id}/complete` |
| Estadísticas | `GET /api/statistics/summary`, `/monthly`, `/categories`, `/comparison`, `/vehicles/{vehicle_id}` |
| Notificaciones | `GET /api/notifications`, `POST /api/notifications/scan`, `GET/PUT /api/notifications/preferences`, `PATCH /api/notifications/{notification_id}/read`, `POST /api/notifications/test` |
| **Administración (rol admin)** | `GET /api/admin/overview`, `/users`, `/vehicles`, `/maintenances` |
| Estado | `GET /health/live`, `GET /health/ready` |

Las operaciones de administración exigen el rol `admin`, donde una cuenta normal recibe `403`. Los usuarios ordinarios solo acceden a vehículos y registros autorizados. Para el catálogo completo de parámetros y ejemplos, consulta [API REST y Swagger](docs/API_REST_SWAGGER.md).

## 5. Tecnologías y ejecución local

**Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL 17, HTTPX y JWT; HTML/CSS/JavaScript, Nginx y Node.js; Docker y Docker Compose; Git/GitHub, GitHub Actions, GHCR, pytest, Ruff y Hadolint. Para IaC se utiliza **Terraform 1.17.2** con el proveedor AWS 5.x y **AWS CLI v2**.

Requisitos locales: Git y Docker Desktop con Docker Compose v2. El despliegue local no necesita que AWS tenga una EC2 activa.

```powershell
# Desde la raíz del repositorio
Copy-Item .env.example .env  # Solo si aún no existe .env
notepad .env
# Configura contraseñas de PostgreSQL, JWT_SECRET e INTERNAL_API_KEY distintos,
# sin dejar valores de ejemplo, y no subas .env a Git.
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
```

Acceso: `http://localhost:8081` (web), `http://localhost:8090/docs` (gateway). Los demás servicios tienen puertos internos o limitados a `127.0.0.1`. Para detener contenedores **sin perder el volumen PostgreSQL**:

```powershell
docker compose down
```

No utilices `docker compose down -v` salvo que quieras eliminar deliberadamente la base de datos. Para detalles de arranque, configuración y seguridad, consulta [docs/README.md](docs/README.md) y [.env.example](.env.example).

## 6. Hito 3: infraestructura como código en AWS

El [guion oficial de la profesora](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito3.md) exige Terraform modular, red segura, cómputo, persistencia, estado remoto, demostración empírica del **Reconciler Pattern** y **teardown**. Se ha realizado en **AWS Europa (Estocolmo, `eu-north-1`)** dentro del Free Plan. La infraestructura del laboratorio estuvo compuesta por:

| Recurso o mecanismo | Implementación |
|---|---|
| **Red** | VPC `10.42.0.0/16`, subred pública `10.42.10.0/24`, privada aislada `10.42.20.0/24`, Internet Gateway, tablas de rutas y Security Group |
| **Seguridad** | Cero reglas de entrada por defecto, salida HTTP/HTTPS/DNS, acceso a Ubuntu mediante **AWS Systems Manager (SSM)** sin SSH |
| **Cómputo** | EC2 `m7i-flex.large`, Ubuntu 24.04, instalación automática por `cloud-init`, Docker Compose |
| **Persistencia** | Volumen EBS **gp3 de 20 GiB, cifrado**, para Docker y PostgreSQL, con volumen raíz también cifrado |
| **Estado remoto** | Bucket S3 privado con cifrado, versionado y `use_lockfile = true`, con credenciales temporales de AWS CLI y ficheros locales excluidos de Git |
| **Reconciler** | Cambio manual de etiqueta EC2 `DriftDemo`, `terraform plan` detectó la diferencia, `terraform apply` restauró `terraform-managed` |
| **Bloqueo** | Dos terminales: una operación retuvo el lock y la otra recibió el error esperado de adquisición en S3 |
| **Teardown** | `terraform destroy`: **20 recursos eliminados**, estado Terraform vacío y verificaciones EC2/EBS/VPC/SG sin recursos del laboratorio |

**El bucket S3 permanece conservado intencionadamente** porque se creó fuera del estado Terraform para reutilizarlo en los siguientes hitos. Su almacenamiento puede consumir créditos, incluso con EC2 eliminada.

### Evidencia resumida del Reconciler Pattern y el teardown

El resultado real del experimento, sin repetir despliegues AWS, fue:

1. **Estado deseado:** `terraform apply` creó 20 recursos, la etiqueta EC2 era `DriftDemo=terraform-managed`.
2. **Drift inducido:** se modificó manualmente en la consola de AWS a `DriftDemo=modificado-manualmente`.
3. **Observación:** `terraform plan` detectó la discrepancia: `0 to add, 1 to change, 0 to destroy`.
4. **Reconciliación:** `terraform apply` devolvió la etiqueta a `terraform-managed`, el nuevo `terraform plan` indicó `No changes`.
5. **Teardown:** `terraform destroy` eliminó 20 recursos, y `terraform state list` no devolvió objetos. **S3 quedó fuera de esa destrucción por decisión explícita**.

![Terraform detecta el drift manual de la etiqueta](docs/evidencias_hito3/evidencia_drift.png)

![Terraform restaura el valor deseado de la etiqueta](docs/evidencias_hito3/update_drift.png)

![Terraform destroy: 20 recursos eliminados](docs/evidencias_hito3/20destroyed.png)

La [memoria de evidencias](docs/HITO3.md) presenta las 27 figuras de la práctica, el bloqueo concurrente de S3 y las consultas posteriores de limpieza.

**Documentación y evidencias:** [Memoria completa del Hito 3, issues #22–#27, con 27 figuras](docs/HITO3.md), [Guía de comandos Terraform](infra/terraform/aws/README.md), [Bitácora de resultados reales](infra/terraform/aws/evidence/observaciones.md). Las capturas se encuentran en `docs/evidencias_hito3/`.

Para reproducir el aprovisionamiento es necesario configurar AWS CLI y `backend.hcl` localmente, comprobar cuotas y créditos y seguir la guía de Terraform. **No se debe ejecutar `terraform apply` innecesariamente**, ya que crea recursos y consume créditos. Los experimentos anteriores ya están documentados.

## 7. Verificación e integración continua

El Hito 4 incorpora [MiGaraje CD](.github/workflows/cd.yml) a los dos workflows anteriores, [MiGaraje CI](.github/workflows/ci.yml) y [Terraform Validation](.github/workflows/terraform.yml). En el commit de revisión del Hito 3 se han verificado las comprobaciones siguientes:

- **CI general:** pruebas `pytest` por cada uno de los seis servicios, análisis de Ruff y formato **obligatorios**, Hadolint, construcción de imágenes, comprobación del frontend e integración end-to-end con PostgreSQL en un entorno desechable. La publicación GHCR se ejecuta en `main`, no en ramas `feature/`.
- **Terraform CI:** `terraform fmt -check -recursive`, `terraform init -backend=false`, `terraform validate` y siete pruebas estructurales. La validación no requiere credenciales AWS ni inicia EC2.

Resultados verificables: [CI general verde](https://github.com/MercheLorenzo/MiGaraje/actions/runs/47514819649) y [Terraform Validation verde](https://github.com/MercheLorenzo/MiGaraje/actions/runs/47514609206). Las pruebas del Hito 3 realizadas en AWS constan en la [memoria](docs/HITO3.md), no se ejecutan automáticamente en GitHub Actions para evitar gastos.

Para repetir localmente la revisión de estructura:

```powershell
python scripts/test_hito3_structure.py
python scripts/test_hito4.py --compose --terraform
```

## 8. Documentación y referencias

| Documento | Contenido |
|---|---|
| [README Hito 1](docs/hito1readme.md) | Snapshot del README principal de `main` antes del Hito 2 |
| [README Hito 2](docs/readme_hito2.md) | Snapshot del README principal de `main` antes del Hito 3 |
| [HITO3.md](docs/HITO3.md) | Memoria de IaC, reconciliación, bloqueo y teardown con capturas |
| [Terraform README](infra/terraform/aws/README.md) | Instalación, backend, `plan`, `apply`, experimentos y destrucción |
| [API REST y Swagger](docs/API_REST_SWAGGER.md) | Contrato del Gateway, rutas y pruebas |
| [Panel de administración](docs/ADMINISTRACION.md) | Modelo de roles, seguridad y uso |
| [Documentación general](docs/README.md) | Arquitectura y guía de ejecución |
| [Contenedores](docs/docker.md), [CI](docs/ci.md), [Pruebas](docs/testing.md) | Documentación técnica complementaria |

Guiones oficiales: [Hito 1](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito1.md) - [Hito 2](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito2.md) - [Hito 3](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito3.md) y [Hito 4](https://github.com/cvillalonga/CC-26-27/blob/main/hitos/hito4.md).

© 2026 Mercedes Lorenzo Aragón. Proyecto académico. El repositorio no incluye credenciales privadas ni datos de usuarios.
