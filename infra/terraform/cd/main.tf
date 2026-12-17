terraform {
  required_version = ">= 1.11, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
  backend "s3" {
    key          = "migaraje/hito4/terraform.tfstate"
    region       = "eu-north-1"
    encrypt      = true
    use_lockfile = true
  }
}

variable "bucket" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.bucket))
    error_message = "Nombre de bucket S3 inválido."
  }
}
variable "ami" {
  type = string
  validation {
    condition     = can(regex("^ami-[0-9a-f]{17}$", var.ami))
    error_message = "Usa la AMI Ubuntu 24.04 x86_64 de Estocolmo seleccionada al preparar H4."
  }
}
variable "github_ids" {
  description = "ID propietario e ID repositorio separados por un guion."
  type        = string
  validation {
    condition     = can(regex("^[0-9]+-[0-9]+$", var.github_ids))
    error_message = "Identificadores numéricos esperados."
  }
}

locals {
  region = "eu-north-1"
  name   = "migaraje-h4"
  az     = "eu-north-1a"
}
provider "aws" {
  region = local.region
  default_tags {
    tags = { Project = "migaraje", Environment = "h4", ManagedBy = "Terraform", Milestone = "Hito4" }
  }
}
data "aws_caller_identity" "current" {}
module "network" {
  source              = "../aws/modules/network"
  name_prefix         = local.name
  availability_zone   = local.az
  vpc_cidr            = "10.44.0.0/16"
  public_subnet_cidr  = "10.44.10.0/24"
  private_subnet_cidr = "10.44.20.0/24"
  trusted_ipv4_cidr   = null
}
module "storage" {
  source            = "../aws/modules/storage"
  name_prefix       = local.name
  availability_zone = local.az
  data_volume_gib   = 20
}
module "compute" {
  source            = "../aws/modules/compute"
  name_prefix       = local.name
  subnet_id         = module.network.public_subnet_id
  security_group_id = module.network.security_group_id
  instance_type     = "m7i-flex.large"
  ami_id            = var.ami
  root_volume_gib   = 24
  drift_marker      = "terraform-managed"
  user_data         = templatefile("${path.module}/bootstrap.sh.tftpl", { volume_id = module.storage.volume_id })
  depends_on        = [module.network]
}

resource "aws_volume_attachment" "docker_data" {
  device_name = "/dev/sdf"
  volume_id   = module.storage.volume_id
  instance_id = module.compute.instance_id
}

output "instance_id" { value = module.compute.instance_id }
output "security_group_id" { value = module.network.security_group_id }
output "data_volume_id" { value = module.storage.volume_id }
output "audit_role" { value = aws_iam_role.github["audit"].arn }
output "deploy_role" { value = aws_iam_role.github["deploy"].arn }
output "document_name" { value = aws_ssm_document.release.name }
