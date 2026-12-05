# MiGaraje — Bitácora de resultados reales del Hito 3 (issues #22–#27)

> Registro resumido de las pruebas efectuadas. La memoria completa y las **capturas originales** están en [`docs/HITO3.md`](../../../../docs/HITO3.md) y [`docs/evidencias_hito3/`](../../../../docs/evidencias_hito3/). No contiene contraseñas ni claves.

- **Fecha de pruebas AWS:** 25 de noviembre de 2026 (según trazas y memoria).
- **Proveedor y región:** AWS, `eu-north-1` (zona de EC2 `eu-north-1a`).
- **Rama desplegada:** `feature/hito3-terraform`.
- **Recursos Terraform:** 20 creados y, al finalizar, 20 destruidos.
- **Estado remoto:** S3 cifrado SSE-S3, versionado y bloqueo con `use_lockfile = true`.
- **Saldo:** créditos promocionales de AWS Free Plan (no implica coste cero).

## 1. Estado inicial y despliegue

- `terraform init -backend-config=".\backend.hcl"` y `terraform validate` correctos.
- `terraform plan`: `20 to add, 0 to change, 0 to destroy`.
- `terraform apply`: `Apply complete! Resources: 20 added, 0 changed, 0 destroyed`.
- EC2 Ubuntu `m7i-flex.large` activa, SSM `Online`; EBS cifrado y montado en `/mnt/migaraje-data`.
- Docker Compose: PostgreSQL 17, frontend y microservicios `Healthy`; migraciones `Exited (0)`.
- HTTP 200 para frontend y gateway `/health/ready` (base de datos OK).

**Evidencias:** `terraform_validate.png`, `evidencia_20added.png`, `instancia_migaraje.png`, `compose_healthy.png`, `curl_pagina.png`.

## 2. Drift inducido y detección

1. Estado deseado: etiqueta EC2 `DriftDemo = terraform-managed`.
2. Cambio desde AWS Console: `DriftDemo = modificado-manualmente`.
3. `terraform plan`: `0 to add, 1 to change, 0 to destroy`, mostrando explícitamente la restauración de la etiqueta.

**Evidencias:** `etiquetas.png` y `evidencia_drift.png`.

## 3. Bloqueo concurrente del estado

En la **terminal A**, `terraform apply` conservó el bloqueo mientras esperaba confirmación. En la **terminal B**, `terraform plan -lock-timeout=5s` devolvió **`Error acquiring the state lock`**, error S3 `412 PreconditionFailed`. El `apply` en espera se canceló mediante `no`, liberando el bloqueo normalmente.

**Evidencia:** `lock_bloqueado.png`. No se utilizó `-lock=false` ni `force-unlock`.

## 4. Reconciliación

- `terraform apply` corrigió únicamente la etiqueta: `0 added, 1 changed, 0 destroyed`.
- La consola AWS confirmó `DriftDemo = terraform-managed`.
- `terraform plan` posterior: `No changes`.

**Evidencias:** `update_drift.png`, `vuelve_terraform-managed.png`, `nodrift.png`.

## 5. Destrucción y limpieza

- `sudo docker compose down` eliminó los contenedores; Docker se detuvo y el EBS fue desmontado (comprobación `findmnt` vacía).
- `terraform plan -destroy`: `0 to add, 0 to change, 20 to destroy`.
- `terraform destroy`: `Destroy complete! Resources: 20 destroyed`.
- `terraform state list`: sin objetos; `terraform plan -destroy` posterior: `No changes`.
- EC2 en `terminated`; consultas sin volúmenes EBS, VPC ni Security Group del laboratorio.

**Evidencias:** `compose_down.png`, `20toDestroy.png`, `20destroyed.png`, `vacio.png`, `no_resultados.png`.

**Recurso conservado expresamente:** bucket privado S3 del backend. Se creó fuera del estado Terraform y queda disponible para los hitos 4–5; **puede seguir consumiendo créditos**. No se afirma que la cuenta AWS completa haya quedado libre de costes.

## 6. Verificaciones del repositorio

- Prueba estructural `python scripts/test_hito3_structure.py`: **7/7**.
- [Terraform Validation](https://github.com/MercheLorenzo/MiGaraje/actions/runs/47514609206): **success**.
- [MiGaraje CI](https://github.com/MercheLorenzo/MiGaraje/actions/runs/47514819649): **success** con Ruff como comprobación obligatoria.

**Nota:** Terraform no es un reconciler que se ejecute permanentemente; las operaciones `plan` y `apply` demuestran observación y restauración en este ejercicio.
