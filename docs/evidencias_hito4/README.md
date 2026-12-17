# Registro de evidencias de MiGaraje, Hito 4

[Memoria](../HITO4.md) y [guía reproducible](../HITO4_GUIA.md). La validación local está resumida en el apartado 17 de la guía. Las filas siguientes corresponden a ejecuciones externas. Sustituye cada estado por su resultado y un enlace relativo a la evidencia o a la ejecución de Actions.

| Prueba | Evidencia necesaria | Resultado real |
|---|---|---|
| #31 Aprovisionamiento | Región, HOST_READY y estado Online. Ocultar cuenta e ID. | Pendiente |
| #32 Seguridad | Nombres de secretos, entornos restringidos a main y alcance de roles. | Pendiente |
| #33 CI y CD | Enlaces, SHA común, origen push, siete digests, salud del Gateway y HTML. | Pendiente |
| #33 Exclusiones | Rama feature, pull request y ejecución fallida sin publicación ni despliegue. | Pendiente |
| #34 Actualización | Dos versiones, duración, muestras, fallos y persistencia de datos ficticios. | Pendiente |
| #34 Fallo | Sonda inválida, CD fallido, ROLLBACK_OK y cabecera restaurada. Retirar el fallo. | Pendiente |
| #35 Deriva | DriftDemo antes y después, plan 2, trabajos omitidos, corrección revisada y nuevo 0. | Pendiente |
| #36 Residencia | EC2 y EBS en la zona elegida, cifrado, S3 de Estocolmo y grupo sin entradas. | Pendiente |
| #37 Retirada | Fecha, plan revisado, resultado, estado vacío, recursos retenidos y revisión de costes. | Pendiente |

## Evidencias seguras

Para guardar cada intento ejecuta `python scripts/hito4.py evidence ID_CI ID_CD` antes de relanzar el mismo workflow. Si no existen registros accesibles, añade manualmente enlaces y capturas revisadas. Para las mediciones usa `python scripts/hito4.py monitor 300` con el túnel abierto. Documenta también cualquier diferencia respecto al resultado esperado.

Evita capturas de planes completos, claves, archivos .env, volcados, usuarios reales, ARN, nombres de bucket, datos de facturación e identificadores privados. Usa únicamente datos ficticios. El repositorio público debe permitir verificar las pruebas sin descubrir información de acceso.
