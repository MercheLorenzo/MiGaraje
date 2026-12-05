# Evidencias del Hito 3 — índices de resultados reales

**Estado: pruebas realizadas y documentadas.** Los resultados y capturas no se guardan duplicados en esta subcarpeta, sino en una ubicación única para evitar inconsistencias:

- **[Memoria oficial del Hito 3 (issues #22–#27)](../../../../docs/HITO3.md)** — relato completo de Terraform, AWS, S3, drift, reconciliación y teardown.
- **[Capturas reales del Hito 3](../../../../docs/evidencias_hito3/)** — 28 imágenes de la sesión y la consola AWS; 27 están referenciadas directamente en la memoria.
- **[Bitácora de experimentos](observaciones.md)** — trazas resumidas de los resultados observados.

## Índice rápido

| Experimento | Capturas destacadas |
|---|---|
| `terraform validate` y primer `apply` | `terraform_validate.png`, `evidencia_20added.png` |
| Red, seguridad y cómputo | `vpc.png`, `rutas_public.png`, `rutas_private.png`, `reglas_entrada.png`, `db_volume.png` |
| Docker, PostgreSQL, acceso SSM | `compose_healthy.png`, `curl_pagina.png`, `migaraje_18081.png` |
| Seguridad y locking S3 | `control_versiones_bucket.png`, `bloquear_acceso_publico_bucket.png`, `cifrado.png`, `lock_bloqueado.png` |
| Drift y reconciliación | `etiquetas.png`, `evidencia_drift.png`, `update_drift.png`, `nodrift.png` |
| Parada y teardown | `compose_down.png`, `20toDestroy.png`, `20destroyed.png`, `vacio.png`, `no_resultados.png` |

**Resultado:** `terraform destroy` eliminó 20 recursos, y las consultas posteriores no encontraron la VPC, EBS ni SG del laboratorio. El **bucket S3 privado** se conserva fuera de ese estado Terraform para los hitos 4–5.

No se deben versionar `.env`, `backend.hcl`, `*.tfvars`, `*.tfstate`, planes binarios ni credenciales. Antes de publicar capturas en repositorios públicos, revisar los metadatos personales visibles.
