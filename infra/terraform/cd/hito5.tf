# La opción privada del Hito 4 se mantiene al omitir TF_VAR_h5_public.
variable "h5_public" {
  type        = bool
  default     = false
  description = "Ventana de evaluación HTTPS. 80 solo para ACME, 443 para Nginx."
}

resource "aws_vpc_security_group_ingress_rule" "h5_web" {
  for_each          = var.h5_public ? { acme = 80, https = 443 } : {}
  security_group_id = module.network.security_group_id
  description       = "MiGaraje H5 ${each.key}"
  ip_protocol       = "tcp"
  from_port         = each.value
  to_port           = each.value
  cidr_ipv4         = "0.0.0.0/0"
}

locals {
  # Documento distinto del que CD puede invocar. Solo lo utiliza el operador.
  h5_payload = base64gzip(file("${path.module}/../../../deploy/hito5_host.py"))
  h5_command = jsonencode({
    schemaVersion = "2.2"
    description   = "MiGaraje H5. TLS y recogida de medidas sin secretos"
    parameters = {
      Operation = { type = "String", allowedValues = ["Ready", "Enable", "Start", "Collect", "Page", "Close", "Quiesce"] }
      Trial     = { type = "String", allowedPattern = "^[a-f0-9]{8}$" }
      Part      = { type = "String", allowedPattern = "^[0-9]{1,3}$" }
    }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "Lab"
      inputs = {
        timeoutSeconds = "700"
        runCommand = [<<-SHELL
          set -eu
          umask 077
          exec 9>/run/migaraje.lock
          flock -n 9 || exit 1
          test -f /opt/migaraje/ready
          mountpoint -q /mnt/migaraje-data
          install -d -m 700 /run/migaraje-h5
          cd /run/migaraje-h5
          echo '${local.h5_payload}' | base64 -d | gzip -d > host.tmp
          mv host.tmp host.py
          exec /usr/bin/python3 host.py '{{ Operation }}' '{{ Trial }}' '{{ Part }}'
        SHELL
        ]
      }
    }]
  })
}

resource "aws_ssm_document" "h5" {
  count           = var.h5_public ? 1 : 0
  name            = "${local.name}-release-h5-${substr(sha256(local.h5_command), 0, 12)}"
  document_type   = "Command"
  document_format = "JSON"
  content         = local.h5_command
  lifecycle {
    create_before_destroy = true
    precondition {
      condition     = length(local.h5_command) < 63000
      error_message = "Documento H5 demasiado grande."
    }
  }
}

output "h5_document" { value = one(aws_ssm_document.h5[*].name) }
