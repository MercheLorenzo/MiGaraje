# Pruebas automatizadas - MiGaraje

MiGaraje incorpora pruebas automatizadas para verificar el funcionamiento de los **seis microservicios backend**, la interfaz web y la integración de la aplicación con PostgreSQL. El proyecto combina **pytest** y **FastAPI TestClient** (pruebas independientes), pruebas HTTP reales con Docker Compose, comprobaciones del frontend con Node.js y validaciones de la infraestructura y los contratos de despliegue de los hitos 3, 4 y 5.

La integración continua se ejecuta mediante [GitHub Actions](../.github/workflows/ci.yml). Su configuración y el proceso de publicación de imágenes se describen con más detalle en [Integración continua](ci.md).

## 1. Estructura de las pruebas

Cada microservicio contiene sus propias pruebas en `services/<nombre>/tests/`:

| Microservicio | Archivos de pruebas |
|---|---|
| `vehicles-service` | `test_vehicles.py`, `test_migrations.py` |
| `maintenance-service` | `test_maintenance.py`, `test_migrations.py`, `test_vechicles_client.py` |
| `maintenance-planning-service` | `test_planning.py`, `test_migrations.py`, `test_task_mileage.py`, `test_vehicles_client.py` |
| `gateway-service` | `test_admin.py`, `test_gateway.py`, `test_legacy_claim.py`, `test_openapi.py`, `test_public_crud.py`, `test_trace.py` |
| `statistics-service` | `test_statistics.py` |
| `notifications-service` | `test_notifications.py` |

A los 17 archivos específicos de los servicios se suman los contratos comunes de [salud](../tests/observability/test_health.py) y [registros JSON](../tests/observability/test_json.py). Se ejecutan dentro de cada servicio para comprobar su implementación real.

Las pruebas comprueban, entre otros aspectos:

- **Gestión de vehículos:** operaciones CRUD, validaciones y migraciones.
- **Mantenimientos:** operaciones CRUD, relación con vehículos, comunicación HTTP simulada y migraciones.
- **Planificación:** reglas y tareas, vencimientos por fecha y kilometraje, filtros de próximas/vencidas y migraciones.
- **Gateway y autenticación:** registro, inicio de sesión, JWT, cambio de contraseña, propiedad de recursos, APIs públicas y documentación OpenAPI/Swagger.
- **Administración:** controles de acceso basados en roles (RBAC), informes globales, filtros y operaciones administrativas de solo lectura.
- **Estadísticas:** cálculos de resúmenes, categorías y agrupaciones temporales usando datos simulados.
- **Notificaciones:** generación de avisos, prevención de duplicados y limpieza al eliminar tareas o vehículos.

## 2. Aislamiento y tipos de pruebas

### 2.1. Pruebas unitarias y de API

Se utiliza **pytest** para ejecutar pruebas de funciones y servicios. Las pruebas que necesitan persistencia utilizan bases **SQLite** independientes o temporales, las pruebas de API pueden utilizar **FastAPI TestClient** y sustituciones de dependencias, mientras que los clientes HTTP externos se simulan cuando corresponde.

Este enfoque permite validar la lógica sin tener que arrancar todos los microservicios ni alterar los datos de PostgreSQL del proyecto.

### 2.2. Pruebas de migraciones

Los servicios de vehículos, mantenimiento y planificación disponen de pruebas que inicializan una base de datos de prueba y verifican la aplicación de migraciones con **Alembic**. No modifican la base de datos de producción.

### 2.3. Pruebas de integración reales

A diferencia de las pruebas aisladas, la integración HTTP levanta un **entorno desechable con PostgreSQL y todos los servicios** mediante Docker Compose y utiliza peticiones reales. Se ejecutan tres scripts desde la raíz del proyecto:

| Script | Qué verifica |
|---|---|
| [`scripts/integration_tests.py`](../scripts/integration_tests.py) | Disponibilidad y comunicación de Vehicles, Maintenance y Planning, y creación y validación de recursos entre servicios |
| [`scripts/e2e_gateway.py`](../scripts/e2e_gateway.py) | Gateway y frontend, Swagger, registro e inicio de sesión, JWT, CRUD, aislamiento de usuarios, kilometraje, planificación, estadísticas y notificaciones |
| [`scripts/e2e_admin.py`](../scripts/e2e_admin.py) | Promoción controlada a administrador, permisos RBAC, revocación del token anterior, informes globales, filtros y prohibición de escritura en la API administrativa |

**Precaución:** `e2e_gateway.py` y `e2e_admin.py` crean datos de prueba y requieren explícitamente `MIGARAJE_E2E_ALLOW_WRITES=1`. Deben ejecutarse **únicamente en una instalación de pruebas con base de datos desechable**. No se recomienda activarlos sobre bases con información que se desee conservar. Aunque los scripts eliminan vehículos de prueba, pueden permanecer cuentas de prueba.

## 3. Instalación de dependencias para las pruebas Python

Se recomienda utilizar **Python 3.12**. Cada microservicio contiene un `requirements-dev.txt` con las dependencias necesarias para sus tests y herramientas de desarrollo.

Ejemplo en PowerShell para Vehicles Service, desde la raíz del repositorio:

```powershell
cd services/vehicles-service
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -v tests ../../tests/observability
```

Para probar otro servicio, repite el procedimiento dentro de su carpeta. Utilizar entornos virtuales independientes evita mezclar dependencias entre microservicios. La carpeta `.venv/` está excluida de Git.

GitHub Actions instala automáticamente las dependencias correspondientes a cada microservicio, por lo que la profesora puede consultar los resultados del CI sin realizar instalaciones locales.

## 4. Ejecución de las pruebas por microservicio

En cada carpeta `services/<nombre>/`, con sus dependencias instaladas, se ejecuta:

```powershell
python -m pytest -v tests ../../tests/observability
```

Para ejecutar los seis microservicios desde la raíz en PowerShell, **si ya tienes instalado y accesible `pytest` y las dependencias de cada servicio en tu entorno Python**, puedes utilizar:

```powershell
$services = @(
    "vehicles-service",
    "maintenance-service",
    "maintenance-planning-service",
    "gateway-service",
    "statistics-service",
    "notifications-service"
)

foreach ($service in $services) {
    Write-Host "`n===== Tests de $service =====" -ForegroundColor Cyan
    Push-Location "services\$service"
    try {
        python -m pytest -v tests ../../tests/observability
        if ($LASTEXITCODE -ne 0) {
            throw "Fallaron los tests de $service"
        }
    }
    finally {
        Pop-Location
    }
}
```

Si utilizas un `.venv` independiente por servicio, sustituye la orden `python -m pytest -v tests ../../tests/observability` del bucle por `& ".\.venv\Scripts\python.exe" -m pytest -v tests ../../tests/observability`.

## 5. Integración continua (GitHub Actions)

El workflow [`MiGaraje CI`](../.github/workflows/ci.yml) se ejecuta con:

- `push` a `main` o a ramas `feature/**`.
- `pull_request` cuyo destino es `main`.
- Ejecución manual mediante `workflow_dispatch`.

El workflow se organiza en siete trabajos.

| Job | Validación |
|---|---|
| `test` | Matriz de los seis microservicios: instalación de dependencias, `ruff check .`, `ruff format --check .` y `python -m pytest -v` seguido de `python -m pytest -q ../../tests/observability` |
| `lint-dockerfiles` | Hadolint sobre los siete Dockerfiles, con umbral de fallo `warning` |
| `build-images` | Construcción del target `production` de las siete imágenes Docker |
| `frontend-checks` | Sintaxis de `frontend/js/app.js` y `frontend/js/theme.js`, regresión del estado de tareas y comprobación de recursos estáticos |
| `integration-tests` | PostgreSQL, migraciones y entorno completo con tres scripts HTTP de integración |
| `h4-checks` | Formato, inicialización sin backend, validación de Terraform y pruebas de H3, H4 y H5 |
| `publish-images` | Publicación de las siete imágenes en GHCR **solo en `main`**, una vez completadas las comprobaciones previas |

Las comprobaciones de **Ruff son obligatorias**: no utilizan `continue-on-error`. Si falla un test, lint, formato, Dockerfile o integración, el job correspondiente falla y no se cumplen las condiciones para publicar nuevas imágenes.

El pipeline utiliza contraseñas **exclusivas para el entorno desechable de CI** y elimina los contenedores y volúmenes de prueba al finalizar. Esos valores no deben reutilizarse en despliegues reales.

Los resultados están disponibles en [GitHub Actions - MiGaraje](https://github.com/MercheLorenzo/MiGaraje/actions) y el historial específico en [MiGaraje CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml).

## 6. Pruebas de la interfaz web

El job `frontend-checks` ejecuta desde la raíz del repositorio:

```bash
node --check frontend/js/app.js
node --check frontend/js/theme.js
node scripts/test_frontend_task_state.cjs
```

El tercer comando comprueba la precedencia de estados de las tareas (pendiente, próxima, vencida o completada) en la lógica real del frontend, incluyendo las condiciones de fecha y kilometraje.

También se verifica que `frontend/index.html` referencia recursos existentes (logo, hoja de estilos y archivos JavaScript).

## 7. Validación específica del Hito 3: Terraform

El workflow independiente [`MiGaraje Hito 3 - Terraform validation`](../.github/workflows/terraform.yml) comprueba el código de infraestructura y su integración con el repositorio. Sus pasos, desde `infra/terraform/aws`, son:

```bash
terraform fmt -check -recursive
terraform init -backend=false -input=false -no-color
terraform validate -no-color
python ../../../scripts/test_hito3_structure.py
```

El último script verifica **siete aspectos estructurales**: archivos y módulos, región seleccionada, tipo de instancia, backend remoto S3, red y almacenamiento, exclusiones de secretos y documentación. Puede ejecutarse directamente desde la raíz:

```powershell
python scripts/test_hito3_structure.py
```

`terraform init -backend=false` evita conectar con el backend remoto de estado, aun así, la inicialización puede descargar proveedores. **Esta validación no ejecuta `terraform apply`, no crea recursos AWS y no sustituye al experimento real de drift ni a la verificación de `terraform destroy`.** Sus evidencias se encuentran en [Memoria del Hito 3](HITO3.md) y en [la documentación Terraform](../infra/terraform/aws/README.md).

### Comprobaciones del Hito 4

```powershell
python -X utf8 scripts/test_hito4.py --compose --terraform
```

Las 24 pruebas comprueban la configuración de los dos proyectos Compose, la correspondencia de imágenes y digests, los controles de seguridad y las rutas de fallo y recuperación. Se valida la configuración de Compose sin iniciar contenedores. El escenario temporal de Terraform obtiene los códigos de salida `0`, `2` y `1`. La [prueba complementaria de eventos](evidencias_hito4/exclusiones/README.md) evalúa la expresión de `trust` con once contextos locales. La [demostración en AWS](evidencias_hito4/README.md) recoge por separado los resultados del entorno real.

### Comprobaciones del Hito 5

```powershell
python -X utf8 scripts/test_hito5.py
```

Los diez contratos del [script de H5](../scripts/test_hito5.py) cubren la exposición HTTPS, los valores de autenticación y versión, los límites del documento SSM, la protección de datos de ejemplo, la correlación, el muestreo, la interpretación de sobrecarga y los informes incompletos. No crean infraestructura.

Con una instalación local activa y datos sintéticos, `python -X utf8 tests/load/local.py --docker --suite` ejecuta los dos perfiles. Para la prueba pública se utiliza [el procedimiento AWS](HITO5_AWS.md), que añade el control del despliegue y la captura de muestras. Los [resultados observados](evidencias_hito5/README.md) se registran por separado de las pruebas automáticas de CI.

## 8. Interpretación de resultados y precauciones

- **Pruebas aisladas:** verifican lógica, APIs, validaciones y errores sin requerir el despliegue completo.
- **Pruebas de integración:** verifican comunicación real y funcionamiento conjunto con PostgreSQL, usando un entorno temporal desechable.
- **Validación Terraform:** comprueba formato, configuración y estructura, pero no aprovisiona ni destruye infraestructura.
- **Publicación GHCR:** no se ejecuta en ramas `feature/**` ni en pull requests, y que el job aparezca como *skipped* en esos casos es el comportamiento esperado.

La ejecución satisfactoria de las pruebas reduce el riesgo de regresiones, pero no garantiza por sí sola el funcionamiento de todos los escenarios posibles. Para revisar los detalles de cualquier fallo, GitHub Actions permite consultar los pasos y registros de cada job.

## 9. Documentación relacionada

- [Integración continua y publicación en GHCR](ci.md).
- [Docker y ejecución de los contenedores](docker.md).
- [API REST y Swagger](API_REST_SWAGGER.md).
- [Memoria y evidencias del Hito 3](HITO3.md).
- [Workflow general](../.github/workflows/ci.yml).
- [Workflow Terraform](../.github/workflows/terraform.yml).
