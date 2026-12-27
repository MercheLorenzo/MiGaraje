# Publicación y verificación de MiGaraje v1.0.0

[Portada](../README.md) · [Operación en AWS](HITO5_AWS.md) · [Ensayo de referencia](evidencias_hito5/aws/bd899b29/README.md) · [Releases publicadas](https://github.com/MercheLorenzo/MiGaraje/releases)

La entrega vincula tres elementos que se comprueban por separado. El commit medido en diciembre es `e04d410c0a05562efceb7c740c23772ed49c0b75`. El commit de la entrega se conoce al integrar la última PR en `main`. La cabecera `X-MiGaraje-Release` identifica el que está sirviendo tráfico. La etiqueta final debe apuntar al segundo una vez comprobado que coincide con el tercero.

## 1. Antes de aprovisionar

1. Integra la documentación revisada con `H4_ENABLED=false` y `H5_PUBLIC=false`. Comprueba en Actions la CI del nuevo push. El CD omitido mientras el laboratorio está retirado es el resultado esperado.
2. En un directorio nuevo, ejecuta [el arranque local de la portada](../README.md#ejecución-local) sin credenciales AWS. Asegúrate de que no haya otro proyecto Compose de MiGaraje activo en ese equipo. Comprueba los ocho contenedores, los cuatro 200, el 401 sin sesión, el registro y la lectura de un vehículo después de volver a entrar. Detén esa copia con `docker compose down`. Anota el SHA probado.
3. En la copia de operación con perfiles AWS y backend privado, actualiza `main`. Reserva tiempo para el arranque, la validación externa y la retirada. Comprueba que la franja sigue siendo la prevista. El 12 de enero de 2027, las 14:00–20:00 de Madrid corresponden a las 13:00–19:00 UTC.
4. Comprueba que la versión esté libre tanto en Git como en [Releases](https://github.com/MercheLorenzo/MiGaraje/releases), incluidos borradores. Ante una etiqueta existente, comprueba su destino antes de continuar. Nunca la muevas para corregir otro despliegue.

```powershell
$repo = "MercheLorenzo/MiGaraje"
git fetch origin --tags
git tag --list v1.0.0
git ls-remote --tags origin "refs/tags/v1.0.0" "refs/tags/v1.0.0^{}"
gh release list -R $repo
```

## 2. Activar la URL real y fijar la revisión de entrega

1. Sigue los pasos 0–9 de [HITO5_AWS.md](HITO5_AWS.md). Comprueba desde el móvil sin Wi-Fi los datos del vehículo, el historial y el nuevo inicio de sesión. Conserva los ID de CI y CD de esta apertura.
2. Tras verificar TLS y obtener `$url` del despliegue actual, prepara una PR breve. Entre los comentarios `disponibilidad-inicio` y `disponibilidad-fin` del README sustituye el aviso por un enlace Markdown a la dirección exacta devuelta por el script. Indica la ventana de validez y advierte que la dirección se libera después. Mantén fuera de Git las credenciales de acceso. Revisa el enlace en la vista previa.
3. Con los controles de la PR en verde, sigue la **opción B del paso 7**. Una actualización de la portada genera otro SHA aunque solo cambie Markdown. Espera la CI del push y el CD nuevos, comprueba los cuatro trabajos y vuelve a desactivar `H4_ENABLED`. Mantén la instancia encendida. La URL debe seguir coincidiendo con el enlace del README.
4. En la copia de operación, con la misma cuenta sintética del paso 9, ejecuta el siguiente bloque. El segundo `seed` comprueba el GET autenticado y los datos. Si la cuenta estuviera vacía podría inicializarla. Comprueba antes su persistencia en el navegador.

```powershell
git switch main
git pull --ff-only origin main
$final = git rev-parse HEAD
$medido = "e04d410c0a05562efceb7c740c23772ed49c0b75"
if ($final -ne (gh api "repos/$repo/commits/main" --jq .sha)) { throw "Revisa la revisión remota" }
git diff --name-status $medido $final
$ci = Read-Host "ID de CI push de la entrega final"
$cd = Read-Host "ID del CD correspondiente a esa CI"
$ciRun = gh run view $ci -R $repo --json headSha,event,headBranch,workflowName,conclusion,url | ConvertFrom-Json
$cdRun = gh run view $cd -R $repo --json headSha,event,workflowName,conclusion,jobs,url,attempt | ConvertFrom-Json
if ($ciRun.headSha -ne $final -or $ciRun.event -ne "push" -or $ciRun.headBranch -ne "main" -or $ciRun.workflowName -ne "MiGaraje CI" -or $ciRun.conclusion -ne "success") { throw "Revisa CI" }
if ($cdRun.headSha -ne $final -or $cdRun.event -ne "workflow_run" -or $cdRun.workflowName -ne "MiGaraje CD" -or $cdRun.conclusion -ne "success") { throw "Revisa CD" }
foreach ($nombre in @("trust","audit","images","deploy")) {
    if (@($cdRun.jobs | Where-Object { $_.name -eq $nombre -and $_.conclusion -eq "success" }).Count -ne 1) { throw "Revisa $nombre" }
}
$url = python -X utf8 scripts/hito5.py url
if ($LASTEXITCODE -ne 0 -or $url -notmatch '^https://[0-9.]+$') { throw "Revisa la dirección" }
if (-not (Select-String -Path README.md -SimpleMatch -Pattern "]($url)")) { throw "Comprueba el enlace exacto en README.md" }
python -X utf8 scripts/hito5.py check
if ($LASTEXITCODE -ne 0) { throw "Revisa TLS, versión y salud" }
python -X utf8 scripts/hito5.py seed
if ($LASTEXITCODE -ne 0) { throw "Revisa el acceso autenticado" }
[DateTime]::UtcNow.ToString("o")
```

Verifica en `trust` el enlace a la ejecución de origen y en `deploy` el color y SHA del mensaje `DEPLOYED`. Contrasta este último con la cabecera de la web. Registra hora UTC y resultado sin incluir correo, tokens ni claves. Repite el arranque local en una copia limpia de la revisión definitiva si ha cambiado la guía o la aplicación.

## 3. Decidir qué resultados corresponden a la entrega

- Si el cambio se limita a documentación y evidencias, comprueba también las versiones de las imágenes, las dependencias, el tipo de máquina y la configuración efectiva. Una reconstrucción puede incorporar dependencias distintas aun con el mismo código.
- Si cualquier cambio pudiera afectar al rendimiento, repite los pasos 10–12 de la guía de AWS. Conserva `bd899b29` como referencia histórica. Identifica el nuevo ensayo y su SHA en las notas, incorpora sus resultados revisados y vuelve a validar la revisión que se publique.
- Si solo se dispone de las medidas de diciembre, atribúyelas expresamente al commit medido. No atribuyas a la versión final una carga que no recibió. Los 14,467 RPS describen el máximo observado en ese ensayo corto, con dos lecturas y una cuenta.

## 4. Crear la etiqueta y publicar

Antes de etiquetar, comprueba los dos enlaces de Actions, el resultado del navegador externo y la ausencia de cambios pendientes. Mantén `main` estable. Ejecuta las órdenes por separado en PowerShell. Este procedimiento presupone que `v1.0.0` está libre.

```powershell
git status -sb
$pendientes = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $pendientes) { throw "Revisa el estado local" }
if ($final -ne (gh api "repos/$repo/commits/main" --jq .sha)) { throw "main ha cambiado" }
$existe = git ls-remote --tags origin "refs/tags/v1.0.0"
if ($LASTEXITCODE -ne 0 -or $existe) { throw "Comprueba la etiqueta remota" }
git tag -a v1.0.0 $final -m "MiGaraje 1.0.0 · Hito 5"
if ($LASTEXITCODE -ne 0) { throw "Revisa la etiqueta local" }
git push origin refs/tags/v1.0.0
if ($LASTEXITCODE -ne 0) { throw "Revisa la publicación de la etiqueta" }
$etiqueta = git ls-remote --tags origin "refs/tags/v1.0.0^{}"
if ($LASTEXITCODE -ne 0 -or ($etiqueta -split '\s+')[0] -ne $final) { throw "El commit remoto no coincide" }
```

Prepara las notas con las variables validadas. El siguiente ejemplo cita el ensayo de diciembre. Si se repitió la medición, incluye también el nuevo informe. Ajusta la franja si cambia. El fichero de trabajo queda fuera del repositorio.

```powershell
$pagina = "https://github.com/$repo"
$docs = "$pagina/blob/v1.0.0/docs"
$notas = Join-Path $env:TEMP ("MiGaraje-" + [guid]::NewGuid().ToString("N") + ".md")
$texto = @"
## MiGaraje 1.0.0
Desde el Hito 4 añadimos sondas de salud, registros JSON correlacionados, acceso HTTPS temporal y pruebas de rendimiento con k6.

[Aplicación]($url) · Solo durante la evaluación del 12 de enero de 2027, de 14:00 a 20:00 en Madrid. Después se libera la dirección.

[Guía de uso]($pagina/blob/v1.0.0/README.md) · [Despliegue]($docs/HITO5_AWS.md)

Revisión verificada [$final]($pagina/commit/$final) · [CI]($($ciRun.url)) · [CD]($($cdRun.url)).
Se comprobaron la portada, la salud y la lectura autenticada desde el exterior.

[Ensayo bd899b29]($docs/evidencias_hito5/aws/bd899b29/README.md) sobre [$medido]($pagina/commit/$medido).
952 lecturas sin fallos. Con seis usuarios se alcanzaron 14,467 RPS y un p99 de 482,165 ms.
Una instancia y un conjunto de datos pequeño limitan la extrapolación. No hubo autoescalado.
"@
[IO.File]::WriteAllText($notas, $texto, [Text.UTF8Encoding]::new($false))
notepad.exe $notas
```

Lee las notas completas antes de publicarlas. Tras guardarlas, comprueba que la etiqueta siga apuntando a la revisión verificada.

```powershell
gh release create v1.0.0 -R $repo --verify-tag --title "MiGaraje v1.0.0 · Hito 5" --notes-file $notas
if ($LASTEXITCODE -ne 0) { throw "Revisa Releases antes de reintentar" }
gh release view v1.0.0 -R $repo --json tagName,isDraft,isPrerelease,url
git ls-remote --tags origin "refs/tags/v1.0.0^{}"
```

Se espera `isDraft=false`, `isPrerelease=false` y el SHA definitivo. Abre la release en una ventana privada y prueba la web, la documentación versionada y las evidencias. Si la etiqueta ya existe pero falló la creación de la release, verifica su destino y reanuda únicamente la publicación.

## 5. Cierre del hito

| Issue | Cuándo se puede cerrar |
|---|---|
| [#45 · Carga](https://github.com/MercheLorenzo/MiGaraje/issues/45) | Una vez integrado el [informe de diciembre](evidencias_hito5/aws/bd899b29/README.md) con las muestras públicas y la interpretación. |
| [#46 · Documentación](https://github.com/MercheLorenzo/MiGaraje/issues/46) | Tras verificar el arranque desde cero, los enlaces a los cuatro hitos y el enlace operativo en la portada final. |
| [#47 · Release](https://github.com/MercheLorenzo/MiGaraje/issues/47) | Con la versión estable publicada, verificados el tag, la CI, el CD y la prueba pública de esa revisión. |
| [#44 · AWS](https://github.com/MercheLorenzo/MiGaraje/issues/44) | Al finalizar la franja acordada, con comprobaciones de disponibilidad, posibles incidencias y retirada documentadas. |

Durante la evaluación comprueba periódicamente desde otra red `/`, `/health/ready` y la cabecera de versión. Registra en UTC la apertura, las comprobaciones intermedias, el cierre y cualquier interrupción. Las comprobaciones puntuales no acreditan por sí solas disponibilidad continua.

Al finalizar, sustituye el enlace temporal por un aviso de cierre en la portada actual y en las notas de la release cuando sean editables. Sigue los pasos 13–15 de la [guía AWS](HITO5_AWS.md). La revisión etiquetada conserva su aviso de vigencia original. Mantén `H4_ENABLED=false` para la PR de retirada y no muevas la etiqueta.

Vincula las evidencias de cada criterio en su issue y ciérralo como completado cuando corresponda. En **Issues → Milestones** abre el Hito 5 y comprueba que no queden tareas abiertas antes de cerrar el hito.
