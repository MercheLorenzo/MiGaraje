# Evidencias del Hito 5

[Volver a la portada](../../README.md) · [Observabilidad y k6](../HITO5_OBSERVABILIDAD_K6.md) · [Operación en AWS](../HITO5_AWS.md)

## 27 de diciembre de 2026 · Prueba pública en AWS

| Pregunta | Dónde comprobarla |
|---|---|
| ¿Qué código se desplegó y por dónde entraba el tráfico? | [CI, CD, reglas de red, TLS y contenedores](aws/bd899b29/DESPLIEGUE.md) |
| ¿Qué podía ver una persona fuera de la red local? | [Sesión y capturas del móvil](aws/bd899b29/DESPLIEGUE.md#2-qué-pudo-hacer-un-usuario-desde-otra-red) |
| ¿Cómo cambió la latencia al duplicar la concurrencia? | [Mediciones, gráfica, muestras y análisis de recuperación](aws/bd899b29/README.md) |
| ¿Cómo se sigue una petición entre servicios? | [Registros y capturas](aws/bd899b29/README.md#registros-y-capturas) |
| ¿Qué se retiró al terminar? | [Cierre e inventario regional](aws/bd899b29/DESPLIEGUE.md#4-coste-y-retirada) |

El ensayo `bd899b29` reúne los ocho JSON públicos, el informe, la gráfica y la evidencia del despliegue. Las imágenes se seleccionaron por lo que acreditan y se recortaron para omitir identificadores de infraestructura y datos de acceso. En los JSON se normalizaron los saltos de línea a LF. Los valores se contrastaron con el informe regenerado desde la copia de trabajo. Los ficheros de `.h5-local` quedan fuera de Git.

## 26 de diciembre de 2026 · Prueba local

El [registro de la terminal](testHito5.png) acompaña los resúmenes originales de [smoke](smoke-20261226T111553169897Z.json) y [suite](suite-20261226T111728904931Z.json). Las cinco fases sumaron 748 lecturas sin fallos. La captura muestra también el mismo `request_id` en el Gateway y en Vehículos.

| Entorno | Lecturas en estrés | Duración | RPS | p95 (ms) | p99 (ms) | Fallos |
|---|---:|---:|---:|---:|---:|---:|
| Local | 352 | 20 s | 17,600 | 214,411 | 332,191 | 0 |
| AWS desde Granada | 434 | 30 s | 14,467 | 233,848 | 482,165 | 0 |

Ambas fases usaron seis usuarios virtuales. Cambiaron la duración, el recorrido de red, el servidor y las condiciones de ejecución. La prueba local permite verificar el escenario antes de desplegar. La diferencia de p99 por sí sola no permite atribuir un coste concreto a HTTPS o a AWS.
