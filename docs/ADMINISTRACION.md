# MiGaraje - Panel de administración (solo lectura)

> **Versión documentada:** arquitectura actual de seis microservicios, API Gateway y frontend incluidos en el Hito 3 (curso 2026–2027). Esta funcionalidad ya forma parte del proyecto, **no hace falta crear una rama específica ni aplicar un ZIP de actualización**.

## 1. Objetivo y alcance

MiGaraje distingue entre cuentas normales (`user`) y cuentas administradoras (`admin`). Un usuario normal consulta y gestiona exclusivamente los vehículos y registros que le pertenecen. Una cuenta `admin` puede acceder, además, a **Administración → Panel global** para obtener una visión general de la instalación.

El panel ofrece:

- Totales globales de usuarios, vehículos, mantenimientos, gastos y coste medio.
- Evolución mensual de gastos y distribución por tipo de mantenimiento.
- Listado de usuarios: nombre, correo, rol, número de vehículos y mantenimientos, y gastos históricos.
- Listado de vehículos: marca, modelo, matrícula, kilometraje, propietario, intervenciones y gastos históricos.
- Listado de mantenimientos: fecha, vehículo, propietario, tipo, descripción y coste.
- Filtros de usuario, vehículo, año y búsqueda textual, según la vista.

**La administración es estrictamente de consulta.** Las rutas `/api/admin/...` solo admiten `GET`. Un administrador tampoco puede utilizar las rutas ordinarias para modificar registros de otras personas: las comprobaciones de propiedad se siguen aplicando en el Gateway.

Los vehículos antiguos sin propietario asignado se muestran como **«Sin asignar»**. Las estadísticas globales abarcan todos los usuarios, mientras que los filtros de usuario y vehículo afectan a sus respectivos listados. El filtro por año afecta a las estadísticas y al listado de mantenimientos; las métricas históricas de usuarios y vehículos no se limitan a un único año.

## 2. Arquitectura y seguridad

- El **Gateway** (`gateway-service`, puerto `8090`) centraliza autenticación JWT y autorización por rol.
- La cuenta se registra siempre con rol `user`. El cliente no puede otorgarse privilegios enviando `role: "admin"` en el registro.
- Solo una persona con acceso autorizado a la terminal del servidor puede promover o degradar cuentas usando el comando interno `app.scripts.set_admin`.
- El menú administrativo se muestra únicamente a cuentas `admin`, pero la seguridad **no depende del menú**: la dependencia `require_admin` del Gateway valida el rol en cada solicitud.
- Los informes obtienen la información de vehículos y mantenimientos mediante **las API REST de los microservicios**, y el Gateway no consulta directamente las tablas privadas de esas otras bases de datos.
- Los hashes de contraseñas no aparecen en los informes.
- Las API internas están protegidas mediante `INTERNAL_API_KEY`. Esta clave no debe introducirse en Swagger ni en el frontend.

Las respuestas habituales son **401** si falta un JWT válido, **403** si el usuario autenticado no tiene rol administrador y **405** si se intenta utilizar un método no permitido en una ruta `/api/admin`.

## 3. Requisitos y puesta en marcha

Para utilizar el panel necesitas el repositorio MiGaraje actualizado, Docker con Docker Compose, el archivo `.env` configurado y una cuenta previamente registrada.

En una instalación nueva, desde la raíz de MiGaraje, ejecuta en PowerShell:

```powershell
Copy-Item .env.example .env
notepad .env
```

Configura una contraseña propia de PostgreSQL y asegúrate de que coincida con las URL `*_DATABASE_URL`. Configura también valores distintos y aleatorios para `JWT_SECRET` e `INTERNAL_API_KEY`. **Si ya tienes un `.env` y datos locales, no los sobrescribas.**

Para iniciar la versión de producción y sus dependencias:

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300 frontend-production
docker compose ps -a
```

El servicio `gateway-migrations` ejecuta `alembic upgrade head` antes del arranque del Gateway. Si procedes de una instalación antigua, la migración `002_admin_role.py` añade `users.role` a las cuentas existentes. El mecanismo de versión del token ya forma parte del modelo de autenticación. Los contenedores de migración que terminan con **`Exited (0)`** han completado correctamente su función.

Para comprobar los registros si hay problemas:

```powershell
docker compose logs --tail 80 gateway-migrations
docker compose logs --tail 80 gateway-service
```

El frontend está disponible en `http://localhost:8081` y el Swagger público del Gateway en `http://localhost:8090/docs`.

## 4. Promover y retirar permisos de administrador

1. Registra una cuenta normal desde el frontend (o mediante `POST /api/auth/register`). No se crea ninguna cuenta administradora por defecto.
2. Desde la raíz de MiGaraje, en el ordenador que ejecuta Docker, promueve la cuenta existente:

   ```powershell
   docker compose exec gateway-service python -m app.scripts.set_admin --email usuario@example.com
   ```

3. El comando debe indicar `Rol actualizado: ... -> admin`. Si la cuenta ya tenía ese rol, indicará que no necesita cambios.
4. **Cierra sesión y vuelve a entrar**. Cambiar el rol incrementa `token_version`, invalidando los JWT emitidos anteriormente.
5. En el menú lateral aparecerá **Administración → Panel global**.

Para retirar el rol administrativo:

```powershell
docker compose exec gateway-service python -m app.scripts.set_admin --email usuario@example.com --role user
```

Vuelve a iniciar sesión para que el navegador reciba un token actualizado. Estas operaciones requieren acceso al contenedor, **no existe una API pública para cambiar roles**.

## 5. Endpoints administrativos del Gateway

Todas las rutas siguientes requieren `Authorization: Bearer <JWT_DE_ADMIN>`:

| Método | Ruta | Contenido |
|---|---|---|
| `GET` | `/api/admin/overview` | Usuarios, vehículos, mantenimientos, totales, coste medio, distribución por categoría y por mes. Parámetro opcional `year`. |
| `GET` | `/api/admin/users` | Usuarios y sus métricas históricas. |
| `GET` | `/api/admin/vehicles` | Vehículos, propietarios y métricas. Filtro opcional `user_id`. |
| `GET` | `/api/admin/maintenances` | Intervenciones y propietarios. Filtros opcionales `user_id`, `vehicle_id` y `year`. |

Por ejemplo:

```text
GET /api/admin/overview?year=2026
GET /api/admin/vehicles?user_id=2
GET /api/admin/maintenances?user_id=2&vehicle_id=5&year=2026
```

Los identificadores anteriores son ilustrativos. Las operaciones de gestión ordinarias (`/api/vehicles`, `/api/maintenances`, etc.) siguen limitadas a los recursos pertenecientes a la cuenta autenticada, también si tiene rol `admin`.

Consulta [API REST y Swagger](API_REST_SWAGGER.md) para el procedimiento completo de autenticación en Swagger.

## 6. Guion de demostración

Utiliza **solo datos ficticios** y un entorno de desarrollo o laboratorio:

1. Registra dos cuentas normales y un tercer usuario que se promoverá a administrador.
2. Crea vehículos y mantenimientos de demostración desde las dos cuentas normales.
3. Verifica que una cuenta no puede ver ni consultar registros de la otra.
4. Promueve la tercera cuenta a `admin` mediante el comando anterior y vuelve a iniciar sesión.
5. Abre el panel global, comprueba los totales y filtra listados por usuario, vehículo o año.
6. Accede con el token de administrador a los cuatro endpoints `/api/admin/...` mediante Swagger.
7. Comprueba que una cuenta normal recibe **403** al consultar el panel, y una solicitud sin token recibe **401**.
8. Confirma que no hay botones para editar o eliminar datos ajenos ni rutas administrativas de escritura.

## 7. Pruebas automatizadas

En el directorio del Gateway, con las dependencias de desarrollo instaladas:

```powershell
cd services/gateway-service
python -m pytest -q
```

En GitHub Actions, `MiGaraje CI` ejecuta las pruebas de todos los microservicios y una integración real con PostgreSQL **desechable**. En particular, el paso administrativo ejecuta:

```powershell
python -m scripts.e2e_admin
```

El script exige la variable `MIGARAJE_E2E_ALLOW_WRITES=1` y **solo debe ejecutarse en una instalación desechable**: crea cuentas, cambia roles y genera datos de prueba, y aunque elimina los vehículos temporales, las cuentas creadas permanecen en la base de datos. El propio workflow crea una base de pruebas temporal y elimina sus volúmenes al terminar.

Consulta [Pruebas](testing.md) y [CI](ci.md) para conocer el resto de comprobaciones.

## 8. Limitaciones y consideraciones

- El panel está orientado al alcance académico y a instalaciones pequeñas. Para mayores volúmenes serían aconsejables paginación en servidor, auditoría de accesos y consultas más eficientes.
- La vista global puede mostrar información de otros usuarios a los administradores autorizados. En instalaciones con personas reales es necesario revisar las obligaciones de privacidad y protección de datos.
- La comunicación entre microservicios no utiliza transacciones distribuidas, y realiza copias de seguridad antes de operaciones delicadas sobre datos valiosos.
- El rol de administrador se gestiona desde una terminal autorizada, nunca desde un botón del navegador.

**Documentación complementaria:** [Frontend](frontend.md) - [API REST y Swagger](API_REST_SWAGGER.md) - [Docker](docker.md) - [Pruebas](testing.md).
