# Recuperación tras el ensayo de reversión

[Índice](../README.md) · [Reversión anterior](../rollback/README.md) · [Informe del intento 5](../run-50159538075-intento5-recuperacion.md)

El [intento 4](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/4) restauró `blue`. Para comprobar que la siguiente entrega podía completarse se desactivó la simulación de fallo y se repitieron los cuatro trabajos de CD con el mismo conjunto de imágenes.

| Comprobación | Resultado |
|---|---|
| Variables antes de repetir CD | [`H4_ENABLED=true` y `H4_SIMULATE_FAILURE=false`](01-variables.png) |
| [Intento 5](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/5) | [Cuatro trabajos correctos](02-resultado.png), plan `0` y siete digests verificados |
| [Trabajo de despliegue](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154721987160) | `CANDIDATE_HEALTHY` y `HEALTH_OK`. El proceso de sustitución duró 63 s. |
| [Verificación por el túnel SSM](03-salud.png) | HTTP 200 para la web, Gateway y base de datos en estado `ok`. La petición anónima a `/api/auth/me` devolvió 401. |

![Registro de la candidata validada y activada en green](05-deploy.png)

La cabecera `X-MiGaraje-Release` devolvió `green-3f75198a41a2175ad18cef58a282764111907814`. El resumen de **Usuario Demo Hito 4** conservó el vehículo de prueba y la intervención de **90,00 €**.

![Resumen final de la cuenta de demostración con el cambio de aceite y su importe](04-resumen.png)

Tras completar la comprobación se [desactivó el despliegue y se retiró la infraestructura](../retirada/README.md).
