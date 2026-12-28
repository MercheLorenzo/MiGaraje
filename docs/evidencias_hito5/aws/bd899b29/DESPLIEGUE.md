# Del despliegue a la retirada del laboratorio

**27 de diciembre de 2026 - Ensayo `bd899b29` - Estocolmo**

[Informe de rendimiento](README.md) - [Guía de operación](../../../HITO5_AWS.md) - [Índice de evidencias](../../README.md)

La aplicación se abrió por HTTPS desde un PC y un móvil fuera de AWS. La misma versión atendió las 952 lecturas de k6 y superó la comprobación de salud posterior. Al cerrar el laboratorio se destruyeron 31 recursos. **La dirección de estas pruebas ya no pertenece al despliegue.** No debe utilizarse para acceder ni para repetir el ensayo.

## Identidad de la versión

| Dato | Registro |
|---|---|
| Código | [e04d410c0a05562efceb7c740c23772ed49c0b75](https://github.com/MercheLorenzo/MiGaraje/commit/e04d410c0a05562efceb7c740c23772ed49c0b75) - color `blue` - [PR #49](https://github.com/MercheLorenzo/MiGaraje/pull/49) |
| Dirección histórica | `https://13.60.200.57` - asignación automática, liberada al retirar la instancia |
| Infraestructura | Una EC2 `m7i-flex.large` en `eu-north-1a`, dos volúmenes EBS cifrados y administración con Session Manager |
| Validaciones | [Terraform](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52137828824) - [CI de main](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52137828790) - [CD, intento 1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/52138213065/attempts/1) |
| Comprobación externa | [Contexto](contexto.json) a las 17:26:08 UTC - ensayo de 17:26:36 a 17:29:34 UTC |

## 1. Aprovisionamiento y entrega

1. El [inventario inicial](capturas/aws01_estadoInicial.png) dio cero instancias en los estados consultados, volúmenes, instantáneas propias y direcciones elásticas en la región. El [plan privado](capturas/aws03_planInicial.png) propuso 28 altas y [Terraform las aplicó](capturas/aws03_1_created.png).
2. El [segundo plan](capturas/aws04_1_plan.png) añadió tres recursos previstos en [hito5.tf](../../../../infra/terraform/cd/hito5.tf). Las [reglas de entrada y la comprobación del servidor](capturas/aws05_reglasYPlan.png) muestran TCP 80 y 443. La administración se hizo por SSM. El grupo de seguridad no abrió SSH, PostgreSQL ni los puertos de los contenedores.
3. La [configuración de entornos](capturas/aws06_configuracionSecretos.png) verificó la restricción a `main` y las identidades separadas. [CI](capturas/aws09_CI.png) probó el código y publicó las imágenes. [CD](capturas/aws10_CD.png) completó `trust`, `audit`, `images` y `deploy`. La [auditoría](capturas/aws11_audit.png) devolvió plan 0 y [el despliegue](capturas/aws12_deploy.png) aprobó la candidata.
4. [Docker en EC2](capturas/aws16_contenedoresHealthy.png) muestra ocho contenedores sanos, incluido PostgreSQL, y cinco migraciones con `Exited (0)`. Cada migración terminó al completar su trabajo.

## 2. Qué pudo hacer un usuario desde otra red

La [comprobación HTTPS](capturas/aws13_httpsSaludYAutenticacion.png) devolvió 200 en la portada, identificó la versión en `X-MiGaraje-Release` y confirmó la salud del Gateway y su base. Sin sesión, las rutas de cuenta y vehículos devolvieron 401. El [certificado para la dirección de la prueba](capturas/aws15_certificado.png) tenía vencimiento el 3 de enero de 2027 a las 07:43 UTC. La siguiente instancia necesitará validar su propia dirección.

El [GET autenticado](capturas/aws17_seed.png) devolvió 200. Desde el navegador del móvil con Wi-Fi desactivado se abrió la web, se cerró sesión y se volvió a entrar. Se conservaron el Toyota Corolla híbrido de 2022, los 45.000 km y el cambio de aceite de 90 €. Esta comprobación de persistencia abarca dos sesiones con la misma base de datos.

<p align="center">
  <img src="capturas/aws19_resumenMovil.jpg" alt="Resumen móvil con un vehículo y 90 euros de gasto" width="30%">
  <img src="capturas/aws20_vehiculoMovil.jpg" alt="Ficha del Toyota Corolla de 2022 con 45.000 km" width="30%">
  <img src="capturas/aws21_historialMovil.jpg" alt="Historial móvil con el cambio de aceite de 90 euros" width="30%">
</p>

## 3. Qué ocurrió bajo carga

La [salida del cliente](capturas/aws27_resultadosK6.png) registra las cinco fases y el código 0. En [el informe](README.md) se pueden contrastar los percentiles, el consumo de recursos y las [muestras de estrés](stress-detalle.json) con los [eventos de consola](capturas/aws26_logsJSON.png). Para seguir una sola lectura entre servicios se utilizó el [mismo identificador completo](capturas/aws26_1_correlacionLogs.png). Tras la carga se verificaron [HTTPS y la base del Gateway](capturas/aws28_saludTrasCarga.png).

## 4. Coste y retirada

Se revisaron los créditos y la vigencia del plan antes de aprovisionar. Se limitó el trabajo a una instancia, una IPv4 automática y dos discos, con concurrencia y tiempos acotados. La facturación acumulada de la cuenta incluye prácticas anteriores. No se dispone de un coste aislado de estas 952 lecturas ni de una hora exacta de destrucción.

| Paso | Qué se puede comprobar |
|---|---|
| [Desactivar la entrega](capturas/aws30_desactivacionCD.png) | `H4_ENABLED` y `H5_PUBLIC` quedaron en `false`. La última entrega figura completada. |
| [Cerrar la web y detener contenedores](capturas/aws31_cierreContenedores.png) | `close` retiró la publicación con el disco todavía montado. `quiesce` mantuvo el acceso cerrado y confirmó el desmontaje. |
| [Revisar los entornos](capturas/aws32_retiradaSecretos.png) | Quedaron tres secretos en `production` y uno en `h4-audit`. La imagen muestra cantidades, sin identificar su contenido. |
| [Plan de destrucción](capturas/aws33_planDestroy.png) y [resultado](capturas/aws34_destroyComplete.png) | Cero altas, cero cambios y 31 bajas. Terraform terminó con código 0. |
| [Inventario final](capturas/aws35_verificacionFinalAWS.png) | El segundo plan de destrucción dio 0. Las consultas de instancias, volúmenes, instantáneas propias, IP elásticas y parámetros temporales dieron cero. Las dos variables seguían desactivadas. |

El procedimiento conserva fuera de este plan el backend S3 de Terraform. Destruir el volumen elimina la base de demostración. La infraestructura y el ejemplo son reproducibles con Terraform y `seed`.

## Evaluación posterior

La defensa está prevista para el **12 de enero de 2027, de 14:00 a 20:00 en Madrid** (13:00–19:00 UTC). Estas evidencias corresponden al ensayo de diciembre sobre `e04d410`. Al recrear la EC2 se obtendrá la URL de esa sesión y se verificará la versión publicada desde otra red según los [pasos de apertura](../../../HITO5_AWS.md). La dirección histórica de este informe quedó liberada.
