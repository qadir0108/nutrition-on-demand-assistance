module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.31"

  cluster_name                   = local.name
  cluster_version                = var.eks_version
  vpc_id                         = module.vpc.vpc_id
  subnet_ids                     = module.vpc.private_subnets
  cluster_endpoint_public_access = false
  enable_irsa                    = true
  cluster_enabled_log_types      = ["api", "audit", "authenticator"]
  cluster_encryption_config      = { resources = ["secrets"], provider_key_arn = aws_kms_key.data.arn }

  eks_managed_node_groups = {
    general = {
      instance_types = var.node_instance_types
      min_size       = var.environment == "prod" ? 3 : 1
      max_size       = var.environment == "prod" ? 9 : 3
      desired_size   = var.environment == "prod" ? 3 : 2
    }
  }
}
