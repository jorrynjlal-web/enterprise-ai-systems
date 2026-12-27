terraform {
  required_version = ">= 1.5.0"
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.20"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.12"
    }
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.50"
    }
  }
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging, or prod."
  }
}

variable "region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "vpc_cidr" {
  description = "VPC CIDR block"
  type        = string
  default     = "10.0.0.0/16"
}

variable "enable_byok" {
  description = "Enable BYOK KMS encryption"
  type        = bool
  default     = true
}

variable "qdrant_replicas" {
  description = "Number of Qdrant replicas"
  type        = number
  default     = 1
}

locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "terraform"
    Project     = "enterprise-ai"
  }
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = merge(local.common_tags, { Name = "enterprise-ai-vpc-${var.environment}" })
}

resource "aws_subnet" "app" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 1)
  availability_zone = data.aws_availability_zones.available.names[count.index]
  tags              = merge(local.common_tags, { Name = "enterprise-ai-subnet-${var.environment}-${count.index + 1}" })
}

data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_kms_key" "app_key" {
  description             = "Enterprise AI BYOK key for ${var.environment}"
  deletion_window_in_days = 30
  enable_key_rotation     = true
  tags                    = merge(local.common_tags, { Name = "enterprise-ai-kms-${var.environment}" })
}

resource "aws_kms_alias" "app_key_alias" {
  name          = "alias/enterprise-ai-${var.environment}"
  target_key_id = aws_kms_key.app_key.id
}

resource "aws_eks_cluster" "main" {
  name     = "enterprise-ai-${var.environment}"
  role_arn = aws_iam_role.cluster.arn
  version  = "1.29"

  vpc_config {
    subnet_ids = aws_subnet.app[*].id
    endpoint_private_access = true
    endpoint_public_access  = false
  }

  encryption_config {
    provider_arn = aws_kms_key.app_key.arn
    resources    = ["secrets"]
  }

  tags = local.common_tags

  depends_on = [
    aws_eks_cluster_policy_attachment,
  ]
}

resource "aws_iam_role" "cluster" {
  name = "enterprise-ai-cluster-${var.environment}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "eks.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = local.common_tags
}

resource "aws_iam_role_policy_attachment" "cluster" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
  role       = aws_iam_role.cluster.name
}

resource "aws_eks_cluster_policy_attachment" "cluster" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSWorkerNodePolicy"
  cluster_name = aws_eks_cluster.main.name
}

resource "helm_release" "enterprise_ai" {
  name       = "enterprise-ai"
  repository = "https://yourorg.github.io/enterprise-ai-systems"
  chart      = "enterprise-ai"
  version    = "1.0.0-enterprise"
  namespace  = "enterprise-ai"
  create_namespace = true

  values = [
    yamlencode({
      replicaCount = var.environment == "prod" ? 3 : 1
      ingress = {
        enabled = var.environment != "dev"
        tls = [{
          secretName = "enterprise-ai-tls-${var.environment}"
          hosts = ["ai.${var.environment}.yourclient.example.com"]
        }]
      }
      guardrails = {
        verificationMode = "strict"
        defaultSpendCapUsd = 500.0
        dailySpendCapUsd = var.environment == "prod" ? 5000.0 : 1000.0
      }
      observability = {
        logFormat = "json"
        auditLogRetentionDays = 90
      }
    })
  ]

  depends_on = [
    aws_eks_cluster.main,
  ]
}

output "cluster_endpoint" {
  value = aws_eks_cluster.main.endpoint
}

output "kms_key_arn" {
  value = aws_kms_key.app_key.arn
}