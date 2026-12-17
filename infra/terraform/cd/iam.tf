locals {
  account      = data.aws_caller_identity.current.account_id
  iam          = "arn:aws:iam::${local.account}"
  state        = "arn:aws:s3:::${var.bucket}/migaraje/hito4/terraform.tfstate"
  transfer     = "arn:aws:ssm:${local.region}:${local.account}:parameter/migaraje/h4/run/*"
  host_role    = "${local.name}-ssm-role"
  environments = { audit = "h4-audit", deploy = "production" }
}
# Free Plan de AWS. Usuarios de servicio sin acceso a consola ni permisos directos.
# Cada rol confía exclusivamente en su propio usuario de la misma cuenta.
# Las claves se gestionan fuera de Terraform para que no lleguen al estado ni al plan.
resource "aws_iam_user" "github" {
  for_each      = local.environments
  name          = "${local.name}-${each.key}-ci"
  force_destroy = false
  tags          = { GitHubEnvironment = each.value, GitHubIds = var.github_ids }
}

resource "aws_iam_role" "github" {
  for_each = local.environments
  name     = "${local.name}-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { AWS = aws_iam_user.github[each.key].arn }
      Condition = {
        StringLike = { "sts:RoleSessionName" = "${each.key}-*" }
      }
    }]
  })
}
resource "aws_iam_role_policy" "audit" {
  name = "plan-only"
  role = aws_iam_role.github["audit"].name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:ListBucket", "s3:GetBucketLocation", "s3:GetBucketVersioning", "s3:GetEncryptionConfiguration", "s3:GetBucketPublicAccessBlock"], Resource = "arn:aws:s3:::${var.bucket}" },
      { Effect = "Allow", Action = "s3:GetObject", Resource = local.state },
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], Resource = "${local.state}.tflock" },
      {
        Effect = "Allow", Resource = "*"
        Action = [
          "ec2:DescribeVpcs", "ec2:DescribeVpcAttribute", "ec2:DescribeSubnets",
          "ec2:DescribeInternetGateways", "ec2:DescribeRouteTables", "ec2:DescribeSecurityGroups",
          "ec2:DescribeSecurityGroupRules", "ec2:DescribeVolumes", "ec2:DescribeVolumesModifications",
          "ec2:DescribeInstances", "ec2:DescribeInstanceAttribute", "ec2:DescribeInstanceTypes",
          "ec2:DescribeInstanceCreditSpecifications", "ec2:DescribeInstanceStatus",
          "ec2:DescribeImages", "ec2:DescribeNetworkInterfaces", "ec2:DescribeTags",
          "ec2:DescribeAvailabilityZones", "ec2:DescribeAddresses"
        ]
        Condition = { StringEquals = { "aws:RequestedRegion" = local.region } }
      },
      {
        Effect = "Allow"
        Action = ["iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:ListInstanceProfilesForRole", "iam:GetInstanceProfile", "iam:ListRoleTags", "iam:ListInstanceProfileTags"]
        Resource = [
          "${local.iam}:role/${local.host_role}", "${local.iam}:role/${local.name}-audit",
          "${local.iam}:role/${local.name}-deploy", "${local.iam}:instance-profile/${local.name}-ssm-profile"
        ]
      },
      {
        Effect   = "Allow"
        Action   = ["iam:GetUser", "iam:ListUserTags"]
        Resource = [for user in aws_iam_user.github : user.arn]
      },
      { Effect = "Allow", Action = ["ssm:GetDocument", "ssm:DescribeDocument", "ssm:DescribeDocumentPermission", "ssm:ListTagsForResource", "ssm:ListDocumentVersions"], Resource = "arn:aws:ssm:${local.region}:${local.account}:document/${local.name}-release-*" }
    ]
  })
}
resource "aws_iam_role_policy" "deploy" {
  name = "release-only"
  role = aws_iam_role.github["deploy"].name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow", Action = "ssm:SendCommand",
        Resource = [aws_ssm_document.release.arn, "arn:aws:ec2:${local.region}:${local.account}:instance/${module.compute.instance_id}"]
      },
      { Effect = "Allow", Action = "ssm:GetCommandInvocation", Resource = "*", Condition = { StringEquals = { "aws:RequestedRegion" = local.region } } },
      { Effect = "Allow", Action = ["ssm:PutParameter", "ssm:DeleteParameter"], Resource = local.transfer },
      { Effect = "Deny", Action = "ssm:PutParameter", Resource = local.transfer, Condition = { StringEquals = { "ssm:Overwrite" = "true" } } }
    ]
  })
}
# El rol estándar de SSM de H3 permite GetParameter(s) general. Restringirlo en H4.
resource "aws_iam_role_policy" "host" {
  depends_on = [module.compute]
  name       = "restrict-transit"
  role       = local.host_role
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Deny", Action = ["ssm:GetParameter", "ssm:GetParameters"], NotResource = local.transfer },
      { Effect = "Allow", Action = "ssm:DeleteParameter", Resource = local.transfer }
    ]
  })
}
