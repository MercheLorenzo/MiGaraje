# Qué eventos pueden activar el despliegue

[Índice de evidencias](../README.md) - [CI](../../../.github/workflows/ci.yml) - [CD](../../../.github/workflows/cd.yml) - [Issue #33](https://github.com/MercheLorenzo/MiGaraje/issues/33)

## Observaciones en GitHub Actions

Para comprobar el efecto del evento se comparó la misma revisión `82e044f` en la rama de trabajo y en la [PR #39](https://github.com/MercheLorenzo/MiGaraje/pull/39) con el commit resultante de su fusión en `main`.

| Ejecución | Evento | Trabajos de CI | Publicación | CD asociado |
|---|---|---|---|---|
| [50157204214](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50157204214) | `push` a `feature/hito4-blue-green` | 23 correctos, 1 omitido | [Omitida](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50157204214/job/154671362033) | Ninguno |
| [50157245551](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50157245551) | `pull_request` hacia `main` | 23 correctos, 1 omitido | [Omitida](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50157245551/job/154672143327) | Ninguno |
| [50159026996](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159026996) | `push` a `main` tras la fusión | 30 correctos | Siete imágenes | [50159538075, intento 1](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50159538075/attempts/1) |

El filtro `branches: [main]` se aplica al evento de finalización de CI. Dentro del flujo de CD, `trust.if` exige también que la CI haya terminado con éxito, que el evento original sea un `push` y que el proyecto, el origen, la ruta del workflow y la variable de activación coincidan. Después se comprueba que el SHA siga siendo el actual de `main`.

## Qué se observó tras retirar el laboratorio

El 20 de diciembre de 2026 se incorporó un cambio de documentación a `main` en el [commit `21c5294`](https://github.com/MercheLorenzo/MiGaraje/commit/21c5294f563e6be58caaefde535240270ec61cd0). El laboratorio ya se había [retirado con `H4_ENABLED=false`](../retirada/README.md). La [CI 50611698700](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611698700) terminó correctamente. GitHub registró el [CD 50611984263](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263) con resultado `skipped`.

| Trabajo de CD | Resultado en GitHub Actions |
|---|---|
| [trust](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263/job/156170210580) | Omitido |
| [audit](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263/job/156170179841) | Omitido |
| [images](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263/job/156170180154) | Omitido |
| [deploy](https://github.com/MercheLorenzo/MiGaraje/actions/runs/50611984263/job/156170180801) | Omitido |

El evento llegó al workflow de CD y ningún trabajo llegó a ejecutarse. En los ensayos de deriva y reversión del 17 de diciembre, en cambio, la CI había pasado y el fallo se produjo durante `audit` o `deploy`.

## Qué sucede si la CI falla

Se probó localmente la expresión real que figura en `jobs.trust.if`. Con `H4_ENABLED=true`, un `push` a `main` y todos los demás datos válidos, se cambió únicamente `conclusion` de `success` a `failure`. El resultado pasó de `true` a `false`. El flujo requiere que `trust` termine correctamente antes de iniciar `audit`. Por tanto, en ese caso quedan bloqueadas la auditoría, la comprobación de imágenes y la entrega.

[Resultados de los once escenarios](resultado.txt) - [Programa de comprobación](probar-eventos.mjs)

El programa carga el YAML y usa `@actions/expressions` para evaluar la condición con datos sintéticos. También comprueba los filtros del evento y las dependencias entre trabajos. Se trata de una prueba de la condición y el grafo de dependencias. Los estados de trabajos observados en GitHub son los de la tabla anterior. No se provocó una CI fallida en `main` ni se ejecutaron los pasos de despliegue en esta simulación.

## Reproducción local opcional

Desde la raíz del proyecto, con Node.js y npm, copia la prueba a un directorio temporal e instala allí las dos dependencias. La comprobación se realizó con Node.js 24.24.0. No se necesitan credenciales de GitHub ni de AWS.

```powershell
$archivoCD = (Resolve-Path .github\workflows\cd.yml).Path
$temporal = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
Copy-Item .\docs\evidencias_hito4\exclusiones\probar-eventos.mjs $temporal.FullName
Push-Location $temporal.FullName
try {
    npm.cmd install --prefix . --ignore-scripts --no-audit --no-fund '@actions/expressions@0.3.62' 'yaml@2.9.1'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias.' }
    node .\probar-eventos.mjs $archivoCD
    if ($LASTEXITCODE -ne 0) { throw 'Revisa la condición y las dependencias del workflow.' }
} finally {
    Pop-Location
}
```

La primera línea de la salida identifica el contenido de `cd.yml` mediante SHA-256 con finales de línea LF. El único caso admitido fue el envío válido desde el repositorio de origen con CD activado.
