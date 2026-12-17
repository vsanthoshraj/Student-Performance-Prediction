variable "aws_profile" {
  type        = string
  description = "Optional AWS CLI named profile. Leave null when exporting short-lived session credentials (e.g. via `aws configure export-credentials --profile Leo-Das`)."
  default     = null

  validation {
    condition     = var.aws_profile == null || length(trimspace(var.aws_profile)) > 0
    error_message = "aws_profile must be null or a non-empty AWS CLI profile name."
  }
}

variable "aws_region" {
  type        = string
  description = "AWS region containing the target default VPC."
  default     = "ap-south-1"

  validation {
    condition     = can(regex("^[a-z]{2}-[a-z-]+-[0-9]+$", var.aws_region))
    error_message = "aws_region must be a valid AWS region identifier (e.g., ap-south-1)."
  }
}

variable "project_name" {
  type        = string
  description = "Project identifier used for resource naming and tagging."
  default     = "edusense"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.project_name))
    error_message = "project_name must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "environment" {
  type        = string
  description = "Deployment environment name."
  default     = "prod"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type (defaults to t3.micro minimum Free Tier configuration; t3.small offers 2 GiB RAM if needed)."
  default     = "t3.micro"

  validation {
    condition = contains([
      "t3.micro",
      "t3.small",
      "t2.micro",
      "t2.small",
      "m7i-flex.large",
    ], var.instance_type)
    error_message = "instance_type must be an x86_64 Free Tier or low-cost instance type (t3.micro, t3.small, t2.micro, t2.small, m7i-flex.large)."
  }
}

variable "root_volume_size" {
  type        = number
  description = "Root EBS gp3 volume size in GiB (Free Tier includes up to 30 GiB)."
  default     = 20

  validation {
    condition     = var.root_volume_size >= 16 && var.root_volume_size <= 30
    error_message = "root_volume_size must be between 16 and 30 GiB to fit Docker images while staying within the 30 GiB Free Tier limit."
  }
}

variable "swap_size_gb" {
  type        = number
  description = "Swap file size in GiB created on the VM to support 9 Docker containers on 1 GiB RAM instances."
  default     = 4

  validation {
    condition     = var.swap_size_gb >= 1 && var.swap_size_gb <= 8
    error_message = "swap_size_gb must be between 1 and 8 GiB."
  }
}

variable "allowed_http_cidrs" {
  type        = list(string)
  description = "CIDR blocks allowed to reach the EduSense NGINX HTTP gateway on port 80."
  default     = ["0.0.0.0/0"]

  validation {
    condition     = length(var.allowed_http_cidrs) > 0 && alltrue([for c in var.allowed_http_cidrs : can(cidrhost(c, 0))])
    error_message = "allowed_http_cidrs must contain at least one valid IPv4 CIDR block."
  }
}

variable "allow_ssh_cidr" {
  type        = string
  description = "Optional single-IP /32 CIDR block for SSH access. Leave null (recommended) to use AWS SSM Session Manager with zero SSH exposure."
  default     = null

  validation {
    condition     = var.allow_ssh_cidr == null || (can(cidrhost(var.allow_ssh_cidr, 0)) && var.allow_ssh_cidr != "0.0.0.0/0" && var.allow_ssh_cidr != "::/0")
    error_message = "allow_ssh_cidr must be null or a restricted IPv4 CIDR (never 0.0.0.0/0)."
  }
}

variable "git_repo_url" {
  type        = string
  description = "Optional public Git repository URL to clone and boot automatically during cloud-init. Leave empty if deploying the local workspace via SSM."
  default     = ""
}

variable "git_branch" {
  type        = string
  description = "Git branch to check out when git_repo_url is provided."
  default     = "v2"
}
