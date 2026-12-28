<p align="center">
  <img src="MiGaraje.png" width="128" alt="MiGaraje">
</p>

# MiGaraje

**El historial, las próximas revisiones y los gastos de tus vehículos en una sola aplicación web.**

¿Cuándo cambiaste el aceite por última vez? ¿Cuántos kilómetros faltan para la siguiente revisión? En MiGaraje puedes buscar la intervención, ver qué piezas utilizaste y programar la siguiente tarea desde el mismo garaje.

[Instalación](#instalación-local) · [Primer recorrido](#tu-primer-vehículo) · [Arquitectura](#arquitectura) · [Despliegue en AWS](#despliegue-en-aws) · [Documentación técnica](README.md)

## Qué puedes hacer

| En la aplicación | Para qué sirve |
|---|---|
| **Mis vehículos** | Guarda la marca, el modelo, el año y el kilometraje de cada vehículo. Puedes añadir matrícula, apodo y notas. |
| **Historial** | Registra la fecha, los kilómetros, el taller, los productos y el coste de cada intervención. |
| **Reglas periódicas y Próximas tareas** | Programa revisiones por días, meses o kilómetros. Al completar una tarea vinculada, la aplicación calcula la siguiente. |
| **Calendario y Notificaciones** | Consulta las tareas con fecha y recibe avisos en la web. El correo requiere configurar SMTP y activar la preferencia. |
| **Resumen y Estadísticas** | Compara los gastos por vehículo, mes y categoría. Los importes proceden de intervenciones registradas. |
| **Exportaciones** | Descarga los gastos en CSV, los datos del garaje en JSON y el calendario en ICS. |

Cada persona accede a su garaje con una cuenta. Las cuentas administradoras tienen además un [panel global de consulta](docs/ADMINISTRACION.md). Para explorar la instalación de demostración utiliza datos ficticios y una contraseña exclusiva.

## Instalación local

El entorno local funciona sin cuenta de AWS. Los comandos requieren Git, PowerShell, `curl.exe`, Python 3.11 o posterior y Docker con Compose v2 compatible con `--wait`. En Windows, inicia Docker Desktop en modo de contenedores Linux y abre PowerShell. Deja libres los puertos 5432, 8000–8002, 8081 y 8090.

### 1. Descarga el proyecto

```powershell
git clone https://github.com/MercheLorenzo/MiGaraje.git
Set-Location MiGaraje
docker compose version
```

Para usar la versión 1.0.0 una vez [publicada](https://github.com/MercheLorenzo/MiGaraje/releases), ejecuta `git switch --detach v1.0.0` en la copia nueva antes del arranque. Si ya tienes una copia, abre la carpeta que contiene `compose.yaml`.

### 2. Crea la configuración privada

Este bloque genera una contraseña para PostgreSQL y dos claves independientes para la sesión y la comunicación interna. Si ya existe un archivo `.env`, se conserva. Mantén juntos los datos y su configuración. Cambiar la contraseña en el archivo por sí solo no actualiza la de una base ya inicializada.

```powershell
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
```

La plantilla [`.env.example`](.env.example) deja el correo desactivado. Puedes usar los avisos dentro de la aplicación sin configurar un servidor SMTP. Mantén `.env` fuera del control de versiones.

### 3. Arranca la aplicación

```powershell
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Revisa Compose y .env" }
docker compose up -d --build --wait --wait-timeout 300 frontend-production
if ($LASTEXITCODE -ne 0) { throw "Consulta docker compose ps -a y los logs" }
docker compose ps -a
curl.exe -fsS http://127.0.0.1:8081/health/ready
```

Abre **[MiGaraje en tu navegador](http://127.0.0.1:8081/)**. Se esperan ocho contenedores saludables y seis tareas terminadas con código 0, una de inicialización y cinco de migración. La última consulta debe indicar `status=ok` y `database=ok` para el Gateway.

Si el arranque falla, revisa `docker compose ps -a` y `docker compose logs --tail 60 db gateway-service frontend-production`. La [guía de Docker](docs/docker.md) describe la red, los datos y las migraciones. El entorno de desarrollo con recarga automática es opcional y utiliza el puerto 8080.

## Tu primer vehículo

1. Pulsa **Crear cuenta** y registra una cuenta de prueba. En **Mis vehículos → Añadir vehículo**, crea un Toyota Corolla de 2022 con 45.000 km.
2. En **Historial → Registrar intervención**, selecciona el vehículo. Introduce la fecha, el kilometraje y una descripción del cambio de aceite. Anota 60 € en piezas y 30 € en mano de obra. Confirma que el coste total es de **90 €**.
3. En **Resumen** verás el gasto total. En **Estadísticas** selecciona el año de la intervención para ver en qué mes se produjo.
4. Abre **Reglas periódicas → Crear regla**. Como ejemplo, indica 15000 en **Intervalo en kilómetros** y 45000 en **Último kilometraje**. Pulsa **Generar tarea**. En **Próximas tareas** comprueba que la siguiente revisión corresponde a **60.000 km**.

Los intervalos son ejemplos. Elige los adecuados para tu vehículo y actualiza los kilómetros cuando cambien. Si solo estableces un vencimiento por kilómetros, la tarea aparecerá en el listado. Añade una fecha si quieres verla también en el calendario.

Para cerrar la instalación y conservar los datos, ejecuta `docker compose down`. Al volver, desde la misma carpeta, ejecuta `docker compose up -d --wait --wait-timeout 300 frontend-production`. La opción `down -v` elimina el volumen local. Las exportaciones de usuario no sustituyen una copia completa de PostgreSQL.

## Arquitectura

La interfaz está escrita en HTML, CSS y JavaScript. En el puerto local 8081, Nginx sirve la web y reenvía `/api/` al Gateway. Este valida la sesión JWT y la propiedad de los recursos antes de consultar los demás servicios.

| Microservicio FastAPI | Puerto interno | Función y persistencia |
|---|---:|---|
| [Gateway](services/gateway-service/) | 8090 | Cuentas, permisos y relación entre usuarios y vehículos · `migaraje_gateway` |
| [Vehículos](services/vehicles-service/) | 8000 | Fichas y kilometraje · `migaraje_vehicles` |
| [Mantenimiento](services/maintenance-service/) | 8001 | Intervenciones y costes · `migaraje_maintenance` |
| [Planificación](services/maintenance-planning-service/) | 8002 | Reglas, tareas y vencimientos · `migaraje_planning` |
| [Notificaciones](services/notifications-service/) | 8004 | Avisos y preferencias · `migaraje_notifications` |
| [Estadísticas](services/statistics-service/) | 8003 | Consulta Vehículos y Mantenimiento por HTTP y agrega los datos sin una base propia. |

Un único PostgreSQL 17 aloja las cinco bases de los servicios. Compose prepara las bases que faltan y Alembic aplica las migraciones. El [diagrama de AWS](README.md#arquitectura) muestra la entrada pública y las comunicaciones internas.

## Despliegue en AWS

La instalación pública se activa durante sesiones de demostración. La IPv4 puede cambiar al recrear la instancia. Usa únicamente la dirección verificada para la sesión en curso. Puedes consultar [las capturas de la web en el móvil](docs/evidencias_hito5/aws/bd899b29/DESPLIEGUE.md#2-qué-pudo-hacer-un-usuario-desde-otra-red) mientras el laboratorio está cerrado.

El despliegue automatizado está vinculado al repositorio de origen y a su entorno de AWS. Requiere permisos de operación, estado privado en S3 y presupuesto. En una copia independiente deben adaptarse las identidades y los controles de despliegue.

1. Revisa los requisitos y el plan de [Terraform](infra/terraform/cd/). El entorno utiliza una EC2 y almacenamiento EBS cifrado.
2. GitHub Actions prueba los servicios y publica siete imágenes en GHCR. Con la entrega habilitada, CD comprueba el commit, la infraestructura y los identificadores de las imágenes antes de desplegar mediante Systems Manager.
3. El proxy envía el tráfico al color activo tras verificar su salud. Nginx ofrece HTTPS en el puerto 443. Las dos versiones comparten PostgreSQL.
4. Comprueba el certificado, la versión y una lectura autenticada desde otra red. Al cerrar el laboratorio se elimina la base de demostración.

Consulta la [guía de despliegue y retirada](docs/HITO5_AWS.md) antes de crear recursos.

## API y comprobaciones

- Abre [Swagger del Gateway](http://127.0.0.1:8090/docs) y sigue los [ejemplos de la API](docs/API_REST_SWAGGER.md). Un acceso anónimo a `/api/vehicles` debe devolver 401.
- Cada API expone [sondas de salud](docs/health-checks.md). Los [registros JSON](docs/logs-json.md) permiten seguir una petición mediante `X-Request-ID`.
- Puedes ejecutar las [pruebas por servicio](docs/testing.md) o probar las lecturas con [Grafana k6](tests/load/README.md). En una instalación de prueba con un vehículo, ejecuta `python -X utf8 tests/load/local.py --docker` para una comprobación breve.

[Manual de uso](docs/README.md) · [Evidencias de rendimiento](docs/evidencias_hito5/README.md) · [Comunicar un problema](https://github.com/MercheLorenzo/MiGaraje/issues)

**Mercedes Lorenzo Aragón** · Máster Universitario en Ingeniería Informática · Universidad de Granada
