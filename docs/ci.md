# Integración continua (CI) - MiGaraje

[MiGaraje CI](../.github/workflows/ci.yml) - [Validación de Terraform](../.github/workflows/terraform.yml) - [MiGaraje CD](../.github/workflows/cd.yml) - [Evidencias de H4](evidencias_hito4/README.md) - [Evidencias de H5](evidencias_hito5/README.md)

## 1. Introducción

MiGaraje utiliza **GitHub Actions** para automatizar las comprobaciones de calidad del código, las pruebas funcionales y de integración, la construcción de contenedores y, cuando procede, su publicación en **GitHub Container Registry (GHCR)**.

La integración continua se estructura en **dos workflows complementarios**:

- **`MiGaraje CI`** (`.github/workflows/ci.yml`): valida los seis microservicios Python, analiza siete Dockerfiles, construye siete imágenes de producción, comprueba los recursos del frontend, ejecuta pruebas HTTP de extremo a extremo y publica imágenes en GHCR cuando se integra código en `main`.
- **`MiGaraje Hito 3 - Terraform validation`** (`.github/workflows/terraform.yml`): verifica el formato y la validez de la infraestructura como código, así como las pruebas estáticas del Hito 3, **sin aprovisionar recursos en AWS**.

Los dos workflows se ejecutan en los runners temporales de GitHub Actions. Por tanto, las comprobaciones CI no requieren mantener encendidos Docker Desktop ni una instancia EC2 en el equipo de desarrollo o en AWS.

## 2. Activación y permisos

### 2.1. Workflow principal (`ci.yml`)

El workflow `MiGaraje CI` se ejecuta en estos eventos:

- **`push` a `main` y `feature/**`:** valida los cambios de la rama correspondiente.
- **`pull_request` cuyo destino es `main`:** ejecuta las comprobaciones antes de la integración.
- **`workflow_dispatch`:** permite ejecutarlo manualmente desde GitHub Actions.

La configuración global utiliza `permissions: contents: read`. Solo el job de publicación recibe `packages: write`, necesario para publicar imágenes en GHCR mediante `GITHUB_TOKEN`.

**La publicación de imágenes está restringida a ejecuciones `push` o `workflow_dispatch` sobre `main`.** En ramas `feature/**` y en pull requests, el job `publish-images` aparece como *skipped* (omitido), esto es intencionado y no indica un error.

### 2.2. Workflow Terraform (`terraform.yml`)

La validación Terraform se activa mediante `push` a `main` o `feature/**`, o mediante pull requests hacia `main`, **solo cuando cambian rutas relevantes**, entre ellas:

- `infra/terraform/**`
- `scripts/test_hito3_structure.py`
- `docs/HITO3.md` y `docs/HITO3_evidencias.md`
- `.github/workflows/terraform.yml`

También admite ejecución manual mediante `workflow_dispatch`. Este workflow tiene permisos globales de solo lectura y **no necesita credenciales AWS** para las comprobaciones que realiza.

## 3. Jobs de `MiGaraje CI`

El workflow principal contiene **siete jobs lógicos**. Algunos se expanden en múltiples ejecuciones mediante matrices (*matrix strategy*).

### 3.1. Pruebas unitarias y calidad Python (`test`)

El job `test` utiliza una matriz con los **seis microservicios**:

| Microservicio | Función principal |
|---|---|
| `vehicles-service` | Gestión de vehículos y kilometraje. |
| `maintenance-service` | Historial de mantenimientos e intervenciones. |
| `maintenance-planning-service` | Reglas de planificación y tareas programadas. |
| `gateway-service` | Acceso REST, autenticación, permisos y administración. |
| `statistics-service` | Cálculo y consulta de estadísticas. |
| `notifications-service` | Gestión de notificaciones y preferencias. |

Para cada servicio se llevan a cabo las siguientes operaciones:

1. Obtener el código del repositorio con `actions/checkout`, fijado al commit que figura en `ci.yml`.
2. Configurar **Python 3.12** con `actions/setup-python@v6`, utilizando caché de dependencias de `pip`.
3. Instalar `requirements-dev.txt`.
4. Ejecutar `ruff check .` para el análisis estático del código.
5. Ejecutar `ruff format --check .` para comprobar el formato Python.
6. Ejecutar `python -m pytest -v` para las pruebas del servicio.
7. Ejecutar `python -m pytest -q ../../tests/observability` con el código de ese mismo servicio para comprobar salud y registros JSON.

**Ruff es obligatorio:** las comprobaciones no utilizan `continue-on-error: true`. Un error de lint o formato hace fallar el job, igual que un fallo en `pytest`.

La opción `fail-fast: false` permite obtener el resultado de cada servicio aunque alguno falle.

### 3.2. Análisis de Dockerfiles (`lint-dockerfiles`)

Se emplea `hadolint/hadolint-action@v3.1.0` para analizar **siete Dockerfiles**, uno del frontend y uno por microservicio:

- `frontend/Dockerfile`
- `services/vehicles-service/Dockerfile`
- `services/maintenance-service/Dockerfile`
- `services/maintenance-planning-service/Dockerfile`
- `services/gateway-service/Dockerfile`
- `services/statistics-service/Dockerfile`
- `services/notifications-service/Dockerfile`

El umbral `failure-threshold: warning` hace que las advertencias de severidad *warning* o superior provoquen el fallo de la comprobación.

### 3.3. Construcción de imágenes Docker (`build-images`)

El job utiliza una matriz para construir **siete imágenes** con `docker build --target production`:

| Componente | Etiqueta local usada en CI |
|---|---|
| Vehicles | `migaraje-vehicles-service:ci` |
| Maintenance | `migaraje-maintenance-service:ci` |
| Planning | `migaraje-maintenance-planning-service:ci` |
| Gateway | `migaraje-gateway-service:ci` |
| Statistics | `migaraje-statistics-service:ci` |
| Notifications | `migaraje-notifications-service:ci` |
| Frontend | `migaraje-frontend:ci` |

Este paso comprueba que las dependencias y los Dockerfiles permiten generar correctamente las imágenes de producción. **La construcción de prueba no publica imágenes** en el registro remoto.

### 3.4. Comprobaciones del frontend (`frontend-checks`)

El job configura **Node.js 22** y valida los recursos estáticos del frontend:

- Comprueba la sintaxis de `frontend/js/app.js` y `frontend/js/theme.js` mediante `node --check`.
- Ejecuta `node scripts/test_frontend_task_state.cjs`.
- Comprueba que `frontend/index.html` referencia los recursos principales y que estos archivos existen (`MiGaraje.png`, `css/style.css`, `js/app.js` y `js/theme.js`).

Con ello se incorpora la interfaz web a las validaciones automatizadas del proyecto.

### 3.5. Pruebas de integración HTTP (`integration-tests`)

El job prepara un entorno **desechable** con PostgreSQL 17 y los servicios definidos en `compose.yaml`. El procedimiento es:

1. Generar un `.env` temporal con **credenciales ficticias exclusivas del CI**.
2. Validar Docker Compose mediante `docker compose config --quiet`.
3. Ejecutar `docker compose up -d --build --wait --wait-timeout 300 frontend-production` para levantar la aplicación y esperar a los *healthchecks*.
4. Ejecutar las tres comprobaciones HTTP de integración:

   - `python scripts/integration_tests.py`: integración original de vehículos, mantenimientos y reglas/tareas de planificación.
   - `python scripts/e2e_gateway.py`: gateway, Swagger, JWT, operaciones CRUD, kilometraje, estadísticas y notificaciones.
   - `python -m scripts.e2e_admin`: autorización por roles (RBAC), informes globales y acceso administrativo de solo lectura.

5. Si una comprobación falla, mostrar `docker compose ps -a` y los logs de los contenedores para el diagnóstico.
6. Ejecutar siempre `docker compose down -v --remove-orphans` para limpiar los contenedores y **volúmenes temporales del runner**.

La variable `MIGARAJE_E2E_ALLOW_WRITES=1` se activa únicamente en los scripts que necesitan escribir datos de prueba dentro de ese entorno desechable. La limpieza con `-v` se aplica **solo a esta infraestructura temporal de CI**: no debe utilizarse de forma indiscriminada en el ordenador del usuario si se desea conservar la base de datos local.

El job dispone de un tiempo máximo de ejecución de 35 minutos.

### 3.6. Contratos de infraestructura y despliegue (`h4-checks`)

El trabajo `h4-checks` de la [CI](../.github/workflows/ci.yml) comprueba el formato de Terraform, inicializa `infra/terraform/cd` sin backend, valida los módulos y ejecuta las pruebas de H3, H4 y [H5](../scripts/test_hito5.py). El ensayo local de los códigos del plan utiliza el proveedor integrado `terraform_data` en una carpeta temporal. El acceso al estado real en S3 solo ocurre durante la auditoría de CD.

### 3.7. Publicación de imágenes GHCR (`publish-images`)

La publicación depende de los seis trabajos anteriores. Cuando terminan correctamente, un `push` o un `workflow_dispatch` sobre `main` puede publicar las siete imágenes. Cada elemento de la matriz guarda su digest como artefacto durante siete días.

Las imágenes se etiquetan con el identificador completo del commit: `sha-<github.sha>`. Por ejemplo, la estructura de una referencia publicada es:

```text
ghcr.io/merchelorenzo/migaraje-vehicles-service:sha-<SHA_COMPLETO_DEL_COMMIT>
```

Las **siete imágenes previstas** son:

| Componente | Repositorio de imagen en GHCR |
|---|---|
| Vehicles | `ghcr.io/merchelorenzo/migaraje-vehicles-service` |
| Maintenance | `ghcr.io/merchelorenzo/migaraje-maintenance-service` |
| Planning | `ghcr.io/merchelorenzo/migaraje-maintenance-planning-service` |
| Gateway | `ghcr.io/merchelorenzo/migaraje-gateway-service` |
| Statistics | `ghcr.io/merchelorenzo/migaraje-statistics-service` |
| Notifications | `ghcr.io/merchelorenzo/migaraje-notifications-service` |
| Frontend | `ghcr.io/merchelorenzo/migaraje-frontend` |

Una vez completado un `push` a `main` con todas las comprobaciones correctas, se puede verificar la publicación en [GitHub Packages](https://github.com/MercheLorenzo?tab=packages). Una ejecución satisfactoria en una rama `feature/**` **no acredita por sí sola la publicación** de las siete imágenes, porque este job se omite deliberadamente.

## 4. Validación de infraestructura Terraform (Hito 3)

El workflow `MiGaraje Hito 3 - Terraform validation` es independiente de `MiGaraje CI`. Sus pasos se ejecutan desde `infra/terraform/aws`:

1. Obtener el código mediante `actions/checkout@v6`.
2. Instalar **Terraform 1.17.2** con `hashicorp/setup-terraform@v4`.
3. Comprobar el estilo HCL: `terraform fmt -check -recursive`.
4. Inicializar módulos y proveedores sin activar el backend S3: `terraform init -backend=false -input=false -no-color`.
5. Validar la sintaxis y los esquemas: `terraform validate -no-color`.
6. Ejecutar `python ../../../scripts/test_hito3_structure.py` para comprobar la estructura, configuración regional, instancia, persistencia, estado remoto, exclusión de secretos y documentación.

**Diferencia entre validación y despliegue:** `terraform init -backend=false` evita consultar el estado remoto S3, pero puede acceder a Internet para descargar proveedores. El workflow **no ejecuta** `terraform plan`, `terraform apply` ni `terraform destroy`, por lo que no crea ni modifica infraestructura AWS. La ejecución real, el experimento de *drift*, el bloqueo de estado y el *teardown* se documentan aparte en [Memoria del Hito 3](HITO3.md) y en [Guía Terraform](../infra/terraform/aws/README.md).

## 5. Herramientas utilizadas

| Herramienta | Finalidad |
|---|---|
| GitHub Actions | Orquestación de los workflows CI e IaC. |
| Python 3.12, `pytest` | Ejecución y pruebas de los seis microservicios. |
| Ruff | Lint y formato Python obligatorios. |
| Hadolint | Análisis de siete Dockerfiles. |
| Docker y Docker Compose | Construcción de imágenes y entorno HTTP de integración. |
| PostgreSQL 17 | Persistencia temporal durante los tests de integración. |
| Node.js 22 | Validación de JavaScript y comprobaciones del frontend. |
| Docker Buildx | Construcción de imágenes para GHCR. |
| GitHub Container Registry | Distribución de imágenes al publicar desde `main`. |
| Terraform 1.17.2 | Comprobaciones de formato, inicialización y validación de IaC. |

## 6. Consulta e interpretación de resultados

Las ejecuciones pueden consultarse en:

- [GitHub Actions - todas las ejecuciones](https://github.com/MercheLorenzo/MiGaraje/actions)
- [MiGaraje CI](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/ci.yml)
- [Terraform Validation](https://github.com/MercheLorenzo/MiGaraje/actions/workflows/terraform.yml)
- [GitHub Packages](https://github.com/MercheLorenzo?tab=packages)

Los estados principales son **Success** (comprobaciones completadas), **Failure** (comprobación fallida) y **Skipped** (job omitido debido a una condición). En `feature/**`, `publish-images` figura como **Skipped** por diseño.

Como evidencia, las ejecuciones de `MiGaraje CI` y `Terraform Validation` del **5 de diciembre de 2026** terminaron correctamente en la rama del Hito 3:

- [MiGaraje CI - ejecución 47521784979](https://github.com/MercheLorenzo/MiGaraje/actions/runs/47521784979)
- [Terraform Validation - ejecución 47521784934](https://github.com/MercheLorenzo/MiGaraje/actions/runs/47521784934)

Estos resultados comprueban la calidad, las pruebas y la validez estática de Terraform, pero **no implican un nuevo despliegue activo en AWS** ni la publicación de imágenes desde la rama `feature/hito3-terraform`.

## 7. Alcance de las comprobaciones

MiGaraje dispone de una integración continua que abarca **seis microservicios, siete imágenes Docker, un frontend web y pruebas HTTP con PostgreSQL**, con controles obligatorios de calidad y pruebas automatizadas. La publicación de imágenes de producción se reserva para `main`, tras superar todas las validaciones.

## 8. Paso de CI a CD

La [CI del 17 de diciembre](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) completó 30 trabajos. Con `H4_ENABLED=true`, un `push` válido a `main` que supera CI habilita la secuencia `trust → audit → images → deploy`. La comprobación de cada digest vincula la entrega con la ejecución exacta de CI. Las [pruebas de exclusión](evidencias_hito4/exclusiones/README.md) documentan los demás eventos.

El [laboratorio de H4](evidencias_hito4/retirada/README.md) quedó retirado con `H4_ENABLED=false`. La validación y la publicación de CI siguen sus propias condiciones. El 20 de diciembre un cambio de documentación en `main` superó [CI](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611698700) y los [cuatro trabajos de CD](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263) quedaron omitidos.

## 9. CI y despliegue público del Hito 5

En la [CI del 27 de diciembre](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52137828790) se publicaron siete imágenes para `e04d410`. El [CD correspondiente](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52138213065) comprobó la revisión, el plan sin diferencias, las reglas 80/443 y la entrega por digest. `H5_PUBLIC` define el valor de `TF_VAR_h5_public` en la auditoría. `H4_ENABLED` habilita la entrega automática de los pushes válidos a `main`.

En una rama `docs/**` la CI principal se activa al abrir o actualizar la PR hacia `main`. Su publicación en GHCR queda reservada al flujo autorizado. El workflow separado de Terraform usa filtros de rutas y puede no aparecer en una PR documental. El ensayo de [k6 contra la EC2](evidencias_hito5/aws/bd899b29/README.md) se inicia de forma controlada desde un cliente externo.
