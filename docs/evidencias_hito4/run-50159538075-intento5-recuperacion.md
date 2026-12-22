# Recuperación en green · CD 50159538075 · Intento 5

[Índice de evidencias](README.md)

Commit CI `3f75198a41a2175ad18cef58a282764111907814`

[CI 50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) — success, intento 1 (2026-12-17T21:13:26Z).

[CD 50159538075](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/5) — success, intento 5.

Primer trabajo iniciado a las 22:20:41 UTC del 17 de diciembre de 2026. Fin del último trabajo a las 22:23:35 UTC.

## Resultados de CD

- [trust](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154721108728) — `success`
- [audit](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154721263717) — `success`
- [images](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154721774281) — `success`
- [deploy](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/job/154721987160) — `success`

## Extracto filtrado del registro de Actions

```text
S3 en eu-north-1 con versionado, SSE-S3 y bloqueo del acceso público.
terraform plan -detailed-exitcode = 0
EC2 en eu-north-1a. IMDSv2 obligatorio, sin entradas en el grupo de seguridad. Dos volúmenes EBS cifrados.
ghcr.io/merchelorenzo/migaraje-vehicles-service:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:8bf63d99bff8315d346ea6c1a7212795375980732c7f5291894e776e3a06a8a5
ghcr.io/merchelorenzo/migaraje-maintenance-service:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:358e0af9c74b5a9c6399bc162336ef9852b71731a9513bb83224a43225206215
ghcr.io/merchelorenzo/migaraje-maintenance-planning-service:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:423f01a79311ae019389278ebabead6c34757e3e4f97b642f1de1519be831dfe
ghcr.io/merchelorenzo/migaraje-statistics-service:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:2dea320043be3b06676bf16086f3ea34f8f2dc66b9d997f159a22ec9d6acc22f
ghcr.io/merchelorenzo/migaraje-gateway-service:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:2bea0b4878ca6316a3e54718573b4a505077589a7434632484002a25812784a1
ghcr.io/merchelorenzo/migaraje-notifications-service:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:13f454743c429ce3860df6c092cc5baba8fb51d990167c1c19e720fa8908e7c4
ghcr.io/merchelorenzo/migaraje-frontend:sha-3f75198a41a2175ad18cef58a282764111907814 → sha256:cef2277cd1b96e9635085d21414024b4f6d57becb7cc9d48c96ff9722e92956b
HEALTH_OK frontend gateway live ready auth401 services=7
DEPLOYED green 3f75198a41a2175ad18cef58a282764111907814 63
```

El último valor de `DEPLOYED` expresa la duración del proceso de sustitución en segundos. La disponibilidad se midió de forma independiente.
