# Documento inmutable. Un cambio en su contenido requiere un apply revisado.
locals {
  payload = base64gzip(jsonencode({
    for filename in ["release.py", "compose.production.yaml", "compose.db.yaml"] :
    filename => file("${path.module}/../../../deploy/${filename}")
  }))
  command = jsonencode({
    schemaVersion = "2.2"
    description   = "Despliegue restringido de MiGaraje en Estocolmo"
    parameters = {
      Run = { type = "String", allowedPattern = "^[0-9]{1,24}-[0-9]{1,5}$" }
    }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "Deploy"
      inputs = {
        timeoutSeconds = "1200"
        runCommand = [<<-SHELL
          set -eu
          umask 077
          exec 9>/run/migaraje.lock
          flock -n 9 || { echo BUSY; exit 1; }
          if ! test -f /opt/migaraje/ready || ! mountpoint -q /mnt/migaraje-data; then echo HOST_NOT_READY; exit 1; fi
          cd /opt/migaraje
          /usr/bin/python3 - <<'PY'
          import base64, gzip, json, pathlib
          files = json.loads(gzip.decompress(base64.b64decode("${local.payload}")))
          for name, value in files.items():
              pathlib.Path(name).write_text(value, encoding="utf-8")
          PY
          exec /usr/bin/python3 release.py '{{ Run }}'
        SHELL
        ]
      }
    }]
  })
}
resource "aws_ssm_document" "release" {
  name            = "${local.name}-release-${substr(sha256(local.command), 0, 12)}"
  document_type   = "Command"
  document_format = "JSON"
  content         = local.command
  lifecycle {
    precondition {
      condition     = length(local.command) < 63000
      error_message = "Paquete SSM demasiado grande."
    }
    create_before_destroy = true
  }
}
