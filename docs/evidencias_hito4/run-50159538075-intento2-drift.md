# Detección de deriva · CD 50159538075 · Intento 2

[Índice de evidencias](README.md)

Commit CI `3f75198a41a2175ad18cef58a282764111907814`

[CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) — success, intento 1 (2026-12-17T21:13:26Z).

[CD 50159538075](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/2) — failure, intento 2.

Primer trabajo iniciado a las 21:36:22 UTC del 17 de diciembre de 2026. Fin del último trabajo a las 21:37:06 UTC.

## Resultados de CD

- [trust](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692075296) — `success`
- [audit](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692226194) — `failure`
- [images](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692646351) — `skipped`
- [deploy](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154692646602) — `skipped`

## Extracto filtrado del registro de Actions

```text
S3 en eu-north-1 con versionado, SSE-S3 y bloqueo del acceso público.
terraform plan -detailed-exitcode = 2
```

Terraform propuso cambios y devolvió `2`. El flujo omitió la comprobación de imágenes y el despliegue. [Ver el cambio de etiqueta y el bloqueo](blue-green-y-deriva/README.md).
