resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_gib
  type              = "gp3"
  encrypted         = true
  tags = {
    Name    = "${var.name_prefix}-docker-postgres"
    Purpose = "Persistencia Docker y PostgreSQL (eliminar en destroy)"
  }
}
