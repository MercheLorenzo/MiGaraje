# MiGaraje - Guía de uso e instalación

**Gestión de vehículos, historial de mantenimientos, planificación, recordatorios y análisis de gastos.**

**Autora:** Mercedes Lorenzo Aragón

**Proyecto académico:** Cloud Computing: Fundamentos e Infraestructuras - Máster Universitario en Ingeniería Informática - Universidad de Granada (2026–2027).

> **Hito 5.** Para un primer recorrido consulta la [guía del proyecto](../README_GLOBAL.md). La [portada](../README.md) reúne la entrega técnica. La documentación histórica se conserva en las portadas de los hitos [1](hito1readme.md), [2](readme_hito2.md), [3](hito3readme.md) y [4](readme_hito4.md).

## Guía de revisión del Hito 5

| Objetivo | Documentación | Comprobación |
|---|---|---|
| Saber si una API puede atender peticiones (#41) | [Salud y dependencias](health-checks.md) | [Respuesta antes y después de la carga](evidencias_hito5/aws/bd899b29/contexto.json) |
| Seguir una petición entre servicios (#42) | [Formato de logs y propagación](logs-json.md) | [Eventos con el mismo identificador](evidencias_hito5/aws/bd899b29/capturas/aws26_1_correlacionLogs.png) |
| Probar los escenarios en local (#43) | [Observabilidad y k6](HITO5_OBSERVABILIDAD_K6.md) | [Comparación de entornos](evidencias_hito5/README.md) |
| Reproducir la publicación HTTPS (#44) | [Operación en AWS](HITO5_AWS.md) | [Entrega, acceso móvil y retirada](evidencias_hito5/aws/bd899b29/DESPLIEGUE.md) |
| Evaluar rendimiento y recuperación (#45) | [Metodología](HITO5_AWS.md#cómo-se-interpretan-las-mediciones) | [Resultados de las cinco fases](evidencias_hito5/aws/bd899b29/README.md) |
| Reproducir y entregar la versión (#46 y #47) | [Instalación](../README.md#ejecución-local) y [versión y acceso](../README.md#versión-y-acceso) | [Historial de versiones publicadas](https://github.com/MercheLorenzo/MiGaraje/releases) |

## ¿Qué problema resuelve?

La información de un vehículo suele estar repartida entre facturas, anotaciones y recordatorios. MiGaraje la reúne en un espacio personal: cuándo se cambió el aceite, qué producto se utilizó, cuánto costó una intervención y cuándo toca la siguiente revisión. Permite gestionar varios vehículos y comparar sus gastos.

## Funciones disponibles

| Módulo | Funcionalidades implementadas |
|---|---|
| **Cuentas y perfil** | Registro, inicio de sesión, edición del nombre, cambio de contraseña con invalidación de sesiones anteriores, cierre de sesión, datos separados por cuenta. |
| **Mi garaje** | Crear, consultar, editar, buscar y eliminar vehículos, marca, modelo, año, tipo, matrícula, combustible, fecha de matriculación, kilometraje, apodo y notas. |
| **Historial** | Crear, consultar, filtrar, editar y borrar intervenciones, fecha, kilómetros, categoría, descripción, taller, productos, pieza, costes de piezas/mano de obra y coste total. |
| **Reglas periódicas** | Crear, editar y eliminar reglas con intervalos en días, meses o km, generar la siguiente tarea calculada y evitar duplicados activos. |
| **Tareas** | Crear tareas manuales o generadas por regla, editarlas, completarlas y eliminarlas, vencimientos por fecha o kilometraje, actualización de la regla al completar una tarea vinculada. |
| **Calendario** | Vista mensual de tareas pendientes con fecha, navegación entre meses y exportación manual a `.ics`. |
| **Estadísticas** | Resumen de gastos, número de intervenciones, coste medio, desglose por categoría, evolución mensual y comparativa entre vehículos, con filtro por año/vehículo. |
| **Notificaciones** | Alertas internas próximas y vencidas, marcarlas como leídas, preferencias de 90/30/7/1 días y envío por correo *opcional* con SMTP. Escaneo periódico mientras el servidor permanece activo. |
| **Exportaciones** | Historial de gastos a CSV, información del garaje a JSON y eventos del calendario a ICS. |
| **Administración** | Panel global de **solo lectura** para cuentas `admin`: usuarios, vehículos, mantenimientos y estadísticas con filtros. La autorización se comprueba en el Gateway. |

Las indicaciones de mantenimiento se configuran por el usuario y **no sustituyen las recomendaciones del fabricante ni una inspección profesional**.

## Arquitectura

La arquitectura vigente contiene **seis microservicios FastAPI**: los tres originales de vehículos, intervenciones y planificación, más Statistics, Notifications y Gateway. Las bases de datos lógicas están separadas dentro de un único PostgreSQL, y el Gateway centraliza la API REST del navegador:

| Componente | Puerto interno | Responsabilidad |
|---|---:|---|
| `vehicles-service` | 8000 | CRUD de vehículos |
| `maintenance-service` | 8001 | Historial y costes |
| `maintenance-planning-service` | 8002 | Reglas, tareas y cálculo de vencimientos |
| `statistics-service` | 8003 | Agregaciones por REST, sin leer directamente bases ajenas |
| `notifications-service` | 8004 | Avisos persistentes, preferencias, escaneo periódico, SMTP opcional |
| `gateway-service` | 8090 | Registro/login, JWT, perfil, asociación usuario↔vehículo y acceso autorizado a las APIs |
| `frontend` | 8080 | Desarrollo: Node.js y live-server |
| `frontend-production` | 80 (8081 en el PC) | SPA servida por Nginx con proxy inverso `/api/` |
| `db` | 5432 | PostgreSQL 17 con cinco bases de datos lógicas |

**Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL 17, HTTPX, JWT y `hashlib.scrypt`, HTML/CSS/JavaScript sin framework ni compilación, Nginx, Node.js y Docker Compose. Cada servicio mantiene carpetas `app/api`, `app/services`, `app/models`, `app/clients`/`repositories` y `tests` cuando corresponden.

```mermaid
flowchart TD
  F["Navegador y Nginx"] --> G["Gateway - JWT y permisos"]
  G --> V["Vehículos"]
  G --> M["Mantenimiento"]
  G --> P["Planificación"]
  G --> S["Estadísticas"]
  G --> N["Notificaciones"]
  S --> V
  S --> M
  G --> D[("PostgreSQL - cinco bases")]
  V --> D
  M --> D
  P --> D
  N --> D
```

Este diagrama resume el acceso desde la web. El [diagrama de AWS](../README.md#arquitectura) incluye las consultas internas de los servicios y la selección del color activo.

Los servicios internos protegen las operaciones reservadas a otros microservicios mediante una **clave interna**, Vehicles, Maintenance y Planning publican puertos de diagnóstico solo en `127.0.0.1`, mientras que Statistics y Notifications no los publican al anfitrión. Las operaciones de usuario del navegador pasan **por el Gateway**, que también se publica únicamente en `127.0.0.1` para el entorno local. Las contraseñas se almacenan mediante scrypt con sal aleatoria y los tokens de sesión caducan tras ocho horas. La [configuración en EC2](HITO5_AWS.md) añade TLS, límites por IP y un proxy de acceso al color activo.

## Cómo arrancar la aplicación (Windows / PowerShell)

**Requisitos para el arranque recomendado.** Git, PowerShell, Docker Desktop con contenedores Linux, Compose v2 con `--wait` y los puertos 8081, 8090, 8000–8002 y 5432 disponibles. Para generar secretos con los ejemplos usa Python 3.11 o posterior. El puerto 8080 solo es necesario para el frontend de desarrollo.

**1. Obtén el código desde GitHub y entra en la carpeta que contiene `compose.yaml`:**

```powershell
git clone https://github.com/MercheLorenzo/MiGaraje.git
Set-Location MiGaraje
```

Si prefieres generar el entorno automáticamente, usa el [bloque de la portada](../README.md#ejecución-local) a partir de `docker compose version` y continúa en el paso 5 una vez iniciado el entorno. El [ensayo en AWS](evidencias_hito5/aws/bd899b29/DESPLIEGUE.md) se documenta por separado.

**2. Crea tu configuración privada (solo si aún no existe `.env`):**

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Si ya tenías `.env`, **no lo sobrescribas**: conserva la contraseña existente y añade las nuevas variables mostradas en `.env.example` (ver [guía de Docker y persistencia](docker.md)).

**3. Edita `.env`:** reemplaza `change_me_locally` por **la misma contraseña** en `POSTGRES_PASSWORD`, las **cinco** URL de bases de datos lógicas y la URL heredada `DATABASE_URL` incluida en el ejemplo. Sustituye `JWT_SECRET` e `INTERNAL_API_KEY` por **dos cadenas largas, distintas y aleatorias**. Puedes generarlas con Python:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Ejecuta ese comando **dos veces**. No publiques `.env` en GitHub. Para iniciar sin correo electrónico, deja vacías las variables SMTP.

**4. Construye e inicia los contenedores:**

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

El comando anterior inicia el frontend de producción y las dependencias necesarias, incluidos PostgreSQL, las migraciones y los seis microservicios. Para arrancar *todos* los servicios definidos en Compose, incluido el frontend de desarrollo, utiliza `docker compose up -d --build`.

**5. Abre la aplicación:**

- **Web recomendada:** http://localhost:8081
- Web en modo desarrollo, solo si iniciaste también `frontend` con `docker compose up -d --build frontend` · http://localhost:8080
- Documentación del Gateway: http://localhost:8090/docs (las operaciones de usuario necesitan un token JWT)

En la web, elige **Crear cuenta**. Después, registra tu primer vehículo y añade un mantenimiento. Puedes crear reglas y pulsar **Generar tarea** para obtener el siguiente vencimiento.

**6. Consultar logs y parar sin borrar datos:**

```powershell
docker compose logs --tail 60 gateway-service notifications-service
docker compose down
```

**No ejecutes `docker compose down -v`**, ya que eliminaría el volumen de PostgreSQL y sus datos.

La guía de contenedores y persistencia se encuentra en **[docker.md](docker.md)**. Si ya tenías una instalación previa, conserva el archivo `.env` y los volúmenes de datos antes de actualizar.

## Desarrollo y pruebas

Los tres servicios originales conservan sus tests. Los nuevos incluyen tests de autenticación, propiedad de vehículos, cálculo de estadísticas y deduplicación de avisos.

```powershell
# Desde la raíz de MiGaraje (ejemplo: Gateway)
Push-Location services/gateway-service
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q tests ../../tests/observability
Pop-Location
```

Las [pruebas de los seis servicios](testing.md) y la integración HTTP con PostgreSQL finalizaron correctamente en la [CI de referencia](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52137828790). El [workflow de CI](ci.md) también comprueba siete Dockerfiles, los recursos del frontend, la observabilidad, los contratos de H4 y H5 y la configuración de Terraform.

## Despliegue del Hito 5

La [guía de AWS](HITO5_AWS.md) describe la publicación temporal por HTTPS, la comprobación de la revisión y las pruebas desde otra red. La IP del ensayo del 27 de diciembre está liberada. En cada apertura se comparte la URL de la instancia activa durante la sesión. La [evidencia de diciembre](evidencias_hito5/aws/bd899b29/README.md) conserva el SHA que recibió las 952 lecturas.

## Despliegue del Hito 4

La [memoria de H4](HITO4.md) describe la auditoría previa y la entrega por digest en AWS. La [guía](HITO4_GUIA.md) separa las pruebas locales de la recreación opcional de la infraestructura. El [laboratorio](evidencias_hito4/retirada/README.md) quedó retirado tras completar las pruebas. Para ejecutar la aplicación local basta con Compose.

## Infraestructura del Hito 3 y evidencias

Terraform define la VPC, las subredes, la seguridad, una instancia EC2 para los contenedores y un volumen EBS cifrado para los datos. El estado remoto se gestiona en un bucket S3 privado con bloqueo. La [memoria del Hito 3](HITO3.md) documenta el despliegue, la inducción manual de *drift*, su detección y reconciliación y la destrucción de los **20 recursos gestionados por Terraform**. Al cerrar el Hito 3 se retiró la EC2 y se conservó el backend S3 para los hitos posteriores.

Para el procedimiento técnico de aprovisionamiento y los requisitos de AWS, consulta [Guía Terraform](../infra/terraform/aws/README.md). La validación de H3 en CI utiliza el backend desactivado y no requiere una infraestructura AWS encendida.

## Avisos por correo

Los avisos **dentro de la aplicación no requieren SMTP**. El correo está desactivado por defecto. Para habilitarlo, configura `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` y activa **Recibir correos** en **Notificaciones → Preferencias**. El servicio utiliza STARTTLS en el puerto configurado y no envía correo cuando no existe una configuración válida.

## Alcance y limitaciones de esta versión

- Los gastos se calculan **solo** a partir de las intervenciones registradas: no estiman combustible, seguro, impuestos ni depreciación.
- `parts_cost` y `labor_cost` se guardan como campos opcionales, y el total `cost` sigue siendo la referencia económica para estadísticas.
- Las reglas se configuran y **la primera tarea se genera desde el botón «Generar tarea»**. Las tareas vinculadas generan la siguiente tarea cuando se completan, y las reglas no crean por sí mismas una tarea hasta que se solicita su primera generación.
- Los avisos de fecha reconocen hitos de 90/30/7/1 días, y los de kilometraje se activan a 1000 km o menos, al llegar o al superar el umbral, según los kilómetros almacenados. No se estima automáticamente el kilometraje futuro.
- No hay subida de facturas, fotografías ni integración automática con Google Calendar: el JSON, CSV e ICS son exportaciones locales, **no sustituyen una copia de seguridad completa de PostgreSQL**.
- El borrado de un vehículo elimina sus registros dependientes mediante varias API, y no existe transacción distribuida entre microservicios. Es recomendable hacer copia de seguridad antes de eliminar información importante.
- El envío programado solo funciona mientras el contenedor de notificaciones esté ejecutándose. Los avisos pueden regenerarse manualmente con **Comprobar avisos**, y se evita repetir el mismo aviso para la misma tarea y plazo.
- La publicación temporal en AWS usa los archivos de producción y la configuración de red de H5. En la instalación local utiliza datos ficticios y evita abrir los puertos de desarrollo a Internet.

## Documentación

- [README del Hito 1](hito1readme.md), [README del Hito 2](readme_hito2.md), [README del Hito 3](hito3readme.md) y [README del Hito 4](readme_hito4.md).
- [README principal actual](../README.md): funcionalidades, arquitectura y evolución hasta el Hito 5.
- [Memoria del Hito 3 con capturas](HITO3.md): IaC, reconciliación y teardown.
- [Docker y persistencia](docker.md), [Frontend](frontend.md), [API REST y Swagger](API_REST_SWAGGER.md), [Administración](ADMINISTRACION.md), [Pruebas](testing.md), [CI](ci.md) y [Health checks](health-checks.md).
- [Diagrama de arquitectura](architecture.mmd), [Guía Terraform](../infra/terraform/aws/README.md) y [convención de commits](COMMIT_CONVENTION.md).

**Repositorio:** https://github.com/MercheLorenzo/MiGaraje

© 2026 Mercedes Lorenzo Aragón. Proyecto académico. Las pruebas utilizan datos ficticios de demostración.
