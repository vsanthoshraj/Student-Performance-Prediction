locals {
  name_prefix = "${var.project_name}-${var.environment}"

  # Pick one deterministic default subnet in the default VPC (single VM, single public IP)
  default_subnet_id = sort(data.aws_subnets.default.ids)[0]

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
