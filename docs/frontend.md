# Frontend de MiGaraje: aplicación web e integración con el Gateway

> Esta guía describe la aplicación web y su comunicación con el Gateway. El [ensayo en AWS del Hito 5](evidencias_hito5/aws/bd899b29/DESPLIEGUE.md) incluye la comprobación desde el navegador de un móvil.

## 1. Introducción

El frontend de MiGaraje es una **aplicación web de una sola página (SPA)** desarrollada con HTML, CSS y JavaScript, sin un framework JavaScript de terceros para sus vistas. Ofrece un espacio personal para gestionar vehículos y mantenimientos, además de un panel de administración de solo lectura para cuentas autorizadas.

Docker Compose ofrece dos formas de servir **la misma aplicación**:

| Servicio de Compose | Tecnología | Dirección local | Uso |
|---|---|---|---|
| `frontend` | Node.js 22 Alpine + `live-server` | `http://localhost:8080` | Desarrollo con cambios en directo |
| `frontend-production` | Nginx Alpine | `http://localhost:8081` | Ejecución de producción/local |

El frontend funciona junto a seis microservicios: Vehicles, Maintenance, Maintenance Planning, Statistics, Notifications y Gateway, además de PostgreSQL 17. El **Gateway** es el punto de entrada para las operaciones del usuario, el navegador no necesita comunicarse directamente con las bases de datos ni enviar claves internas de los microservicios.

## 2. Estructura de archivos

| Ruta | Función |
|---|---|
| `frontend/index.html` | Contenedores, menús, formularios de acceso y estructura accesible de la SPA |
| `frontend/css/style.css` | Estilos, diseño responsive y variantes claro/oscuro |
| `frontend/js/app.js` | Navegación, formularios, estado de sesión y llamadas al Gateway |
| `frontend/js/theme.js` | Preferencia de tema claro/oscuro |
| `frontend/MiGaraje.png` | Identidad gráfica |
| `frontend/Dockerfile` | Objetivos de construcción `development` y `production` |
| `frontend/nginx.conf` | Servidor de estáticos y proxy inverso de `/api/` en producción |

Existen archivos `indexv*.html`, `stylev*.css` y `appv1.js` que corresponden a versiones anteriores de la interfaz. **La versión activa utiliza `index.html`, `css/style.css`, `js/app.js` y `js/theme.js`.**

## 3. Funcionalidades disponibles

Tras registrarse o iniciar sesión, el usuario accede a una interfaz con navegación lateral y vistas diferenciadas:

| Sección | Funcionalidad |
|---|---|
| **Resumen** | Información general de vehículos, próximos mantenimientos e historial reciente |
| **Mis vehículos** | Alta, consulta, edición y eliminación de vehículos propios |
| **Historial** | Registro y consulta de mantenimientos y gastos |
| **Reglas periódicas** | Reglas de revisión según tiempo o kilometraje |
| **Próximas tareas** | Consulta de vencimientos, filtros y finalización de tareas |
| **Calendario** | Visualización mensual de tareas con fecha y exportación `.ics` |
| **Estadísticas** | Gastos por mes, categoría y vehículo, con selección de año |
| **Notificaciones** | Avisos, preferencias y revisión de recordatorios |
| **Mi perfil** | Datos de cuenta, modificación de nombre, cambio de contraseña y exportaciones |
| **Administración** | Listados, estadísticas y filtros globales de **solo lectura** para cuentas con rol `admin` |

Entre las exportaciones locales disponibles se encuentran **CSV** (gastos), **JSON** (datos del garaje) e **ICS** (calendario). La aplicación permite activar el **tema claro u oscuro** mediante botones visibles en la pantalla de acceso y en la sesión.

El diseño está adaptado a distintos tamaños de pantalla mediante reglas CSS `@media`, navegación adaptable y componentes responsive. La aplicación no requiere una compilación de frontend con npm para generar los archivos estáticos de producción.

## 4. Arquitectura de comunicación HTTP

La comunicación cambia según el modo de ejecución, tal como está programado en `frontend/js/app.js`:

```javascript
const API = location.port === '8080' ? 'http://localhost:8090/api' : '/api';
```

### 4.1. Desarrollo (`localhost:8080`)

El navegador carga la aplicación desde `http://localhost:8080` y envía las llamadas REST a `http://localhost:8090/api`.

Como se trata de **orígenes distintos**, el Gateway configura CORS para `http://localhost:8080` y `http://localhost:8081`, permitiendo los métodos y encabezados necesarios. El frontend envía su token de usuario mediante la cabecera `Authorization: Bearer ...`, no mediante una clave interna.

**Limitación del modo desarrollo:** el código utiliza literalmente `localhost:8090`, esta configuración está diseñada para abrirse en el mismo ordenador que ejecuta Docker Compose. Si la página se accede desde otro dispositivo, `localhost` apuntará a ese dispositivo y habría que adaptar la configuración de API.

### 4.2. Producción (`localhost:8081`)

En producción, las llamadas utilizan rutas relativas `/api/...`. Nginx sirve los archivos de la SPA y reenvía las peticiones a la red privada Docker:

```nginx
location /api/ {
    proxy_pass http://gateway-service:8090;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_http_version 1.1;
    proxy_connect_timeout 10s;
    proxy_read_timeout 30s;
}
```

Por ejemplo, una petición del navegador a `http://localhost:8081/api/vehicles` se transmite al Gateway como `/api/vehicles`. De esta manera, frontend y API comparten origen para el navegador, sin necesidad de CORS para ese recorrido. Nginx también aplica cabeceras de seguridad y devuelve `index.html` para las rutas de navegación de la aplicación.

```mermaid
flowchart LR
    B[Navegador] -->|HTTP 8081| N[Nginx: frontend-production]
    N -->|/api/| G[Gateway 8090]
    G --> V[Vehicles 8000]
    G --> M[Maintenance 8001]
    G --> P[Planning 8002]
    G --> S[Statistics 8003]
    G --> A[Notifications 8004]
    G --> D[(PostgreSQL: base Gateway)]
```

El esquema simplifica las dependencias: otros servicios acceden también a sus bases de datos y pueden comunicarse entre sí por HTTP.

## 5. Identidad, sesiones y autorización

- El usuario puede **crear una cuenta**, iniciar sesión, consultar su perfil y cambiar su contraseña mediante el Gateway.
- El token JWT se guarda en **`sessionStorage`** bajo la clave `migaraje_token`, de modo que está asociado a la sesión de la pestaña del navegador. Se añade como `Authorization: Bearer` a las llamadas protegidas.
- Si el Gateway devuelve `401` para una sesión caducada o inválida, el frontend elimina el token y vuelve a mostrar la pantalla de acceso.
- El Gateway comprueba la propiedad de vehículos y registros; ocultar botones en el navegador **no sustituye** estas validaciones del servidor.
- El menú **Administración → Panel global** aparece cuando el usuario autenticado tiene rol `admin`. Las rutas `/api/admin/...` aplican control de acceso en el Gateway y solo ofrecen operaciones de consulta.
- El tema claro/oscuro se recuerda por separado en **`localStorage`** mediante la clave `migaraje_theme`. La preferencia visual no está mezclada con los datos del usuario ni con las credenciales.

No se debe introducir `INTERNAL_API_KEY` en el frontend. La autenticación de las personas se realiza mediante JWT y los permisos se verifican en el Gateway.

Consulta [Guía de API REST y Swagger](API_REST_SWAGGER.md) y [Panel de administración](ADMINISTRACION.md).

## 6. Configuración de Docker Compose y requisitos

Para ejecutar MiGaraje desde un clon nuevo del repositorio:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Debes configurar contraseñas de PostgreSQL y valores propios para `JWT_SECRET` e `INTERNAL_API_KEY`. Los valores de ejemplo no deben utilizarse como secretos reales. Las URL de las bases de datos deben compartir las credenciales configuradas para PostgreSQL.

Después, desde la raíz de MiGaraje:

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

La orden anterior inicia el frontend de producción y los servicios dependientes. Para el frontend de desarrollo:

```powershell
docker compose up -d --build frontend
```

Para arrancar ambos modos junto al resto de la pila:

```powershell
docker compose up -d --build
```

En Compose, el frontend de desarrollo monta la carpeta `frontend/` para reflejar los cambios. La imagen de producción se construye con los archivos estáticos: **tras modificar CSS, HTML o JS, vuelve a construir el frontend de producción**.

## 7. Direcciones útiles y diagnóstico

| Componente | Dirección local |
|---|---|
| Interfaz en desarrollo | http://localhost:8080 |
| Interfaz en producción | http://localhost:8081 |
| Swagger UI del Gateway (operaciones de usuario) | http://localhost:8090/docs |
| ReDoc del Gateway | http://localhost:8090/redoc |
| Estado del Gateway | http://localhost:8090/health/ready |
| Swagger Vehicles (diagnóstico interno desde el anfitrión) | http://localhost:8000/docs |
| Swagger Maintenance (diagnóstico interno desde el anfitrión) | http://localhost:8001/docs |
| Swagger Planning (diagnóstico interno desde el anfitrión) | http://localhost:8002/docs |

**Statistics (8003) y Notifications (8004) no están publicados al anfitrión.** El frontend utiliza sus funcionalidades a través del Gateway. Asimismo, los puertos 8000, 8001, 8002 y 8090 están ligados a `127.0.0.1` en `compose.yaml`.

Para consultar estados y registros:

```powershell
docker compose ps -a
docker compose logs --tail 80 frontend-production
docker compose logs --tail 80 gateway-service
docker compose logs --tail 80 notifications-service
Invoke-WebRequest -UseBasicParsing http://localhost:8081/
Invoke-WebRequest -UseBasicParsing http://localhost:8090/health/ready
```

Un código HTTP `200` al cargar la web solo demuestra que los archivos estáticos se sirven; para verificar la integración funcional, comprueba también inicio de sesión, llamadas al Gateway y pruebas de integración.

## 8. Validación automática e integración

El workflow [`MiGaraje CI`](../.github/workflows/ci.yml) incorpora un job `frontend-checks` que:

1. Comprueba la sintaxis de `frontend/js/app.js` y `frontend/js/theme.js` con `node --check`.
2. Ejecuta `node scripts/test_frontend_task_state.cjs` para verificar la precedencia de estados de vencimiento por fecha y kilometraje.
3. Comprueba que las referencias estáticas de `index.html` apuntan a recursos existentes.

Además, las pruebas end-to-end levantan el frontend de producción y el Gateway con PostgreSQL, y ejercitan registro, inicio de sesión, CRUD, permisos, estadísticas, avisos y administración usando `scripts/e2e_gateway.py` y `scripts/e2e_admin.py`. Los scripts **crean datos de prueba** y deben ejecutarse únicamente contra entornos desechables preparados para ello, el workflow configura sus propios secretos temporales y elimina sus volúmenes de prueba al finalizar.

Estas comprobaciones complementan los tests de los seis microservicios. Los detalles están en [Pruebas](testing.md) y [CI](ci.md).

## 9. Frontend en AWS

### Acceso por túnel en el Hito 3

El Hito 3 aprovisionó con Terraform una EC2 y un volumen EBS cifrado para ejecutar MiGaraje con Docker. La plantilla `infra/terraform/aws/templates/cloud-init.sh.tftpl` arrancó **únicamente el frontend de producción**, accesible durante la práctica mediante un túnel de **AWS Systems Manager (SSM)** y no como una web expuesta públicamente.

Tras demostrar el despliegue, la detección de *drift*, la reconciliación y la destrucción, se ejecutó `terraform destroy`. **No hay una web AWS permanentemente activa en este momento**, la documentación y las capturas de la demostración se conservan en [Hito 3](HITO3.md).

### Acceso público en el Hito 5

En la ventana de evaluación el navegador utiliza un único origen HTTPS. El proxy de EC2 selecciona el color activo. El [Nginx del frontend](../frontend/nginx.conf) sirve los recursos web y reenvía `/api/`, `/health`, `/health/live` y `/health/ready` al Gateway. Las rutas protegidas exigen autenticación también desde el exterior. Se comprobó el acceso con datos móviles y se conservan el [resumen](evidencias_hito5/aws/bd899b29/capturas/aws19_resumenMovil.jpg), la [ficha del vehículo](evidencias_hito5/aws/bd899b29/capturas/aws20_vehiculoMovil.jpg) y el [historial](evidencias_hito5/aws/bd899b29/capturas/aws21_historialMovil.jpg).

## 10. Apagado sin pérdida de datos

Para detener el entorno local y conservar el volumen PostgreSQL:

```powershell
docker compose down
```

No añadas `-v` si deseas mantener tus datos. La documentación de persistencia, salud y redes está en [Docker](docker.md).
