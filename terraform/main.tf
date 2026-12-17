# -----------------------------------------------------------------------------
# Data Sources: Default VPC, Subnets, and Latest Ubuntu 22.04 LTS AMI
# -----------------------------------------------------------------------------

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }

  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

data "aws_ssm_parameter" "ubuntu_ami" {
  name = "/aws/service/canonical/ubuntu/server/22.04/stable/current/amd64/hvm/ebs-gp2/ami-id"
}

# -----------------------------------------------------------------------------
# IAM Role & Instance Profile (SSM Session Manager — avoids opening port 22)
# -----------------------------------------------------------------------------

data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "ec2_ssm" {
  name               = "${local.name_prefix}-ec2-ssm-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
  description        = "Allows AWS Systems Manager Session Manager and Run Command on the EduSense EC2 VM."
}

resource "aws_iam_role_policy_attachment" "ec2_ssm_core" {
  role       = aws_iam_role.ec2_ssm.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "this" {
  name = "${local.name_prefix}-ec2-profile"
  role = aws_iam_role.ec2_ssm.name
}

# -----------------------------------------------------------------------------
# Security Group (Default VPC, HTTP 80 only; optional restricted SSH)
# -----------------------------------------------------------------------------

resource "aws_security_group" "web" {
  name        = "${local.name_prefix}-vm-sg"
  description = "Security group for EduSense single-VM deployment in default VPC"
  vpc_id      = data.aws_vpc.default.id

  tags = {
    Name = "${local.name_prefix}-vm-sg"
  }
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  for_each = toset(var.allowed_http_cidrs)

  security_group_id = aws_security_group.web.id
  description       = "Allow HTTP traffic to EduSense NGINX Gateway"
  cidr_ipv4         = each.value
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_ingress_rule" "ssh" {
  count = var.allow_ssh_cidr != null ? 1 : 0

  security_group_id = aws_security_group.web.id
  description       = "Allow restricted SSH access from approved admin CIDR"
  cidr_ipv4         = var.allow_ssh_cidr
  from_port         = 22
  to_port           = 22
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "https_out" {
  security_group_id = aws_security_group.web.id
  description       = "Allow outbound HTTPS for SSM, apt packages, Docker pulls, and webhooks"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "http_out" {
  security_group_id = aws_security_group.web.id
  description       = "Allow outbound HTTP for Ubuntu apt package repositories"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "smtp_tls_out" {
  security_group_id = aws_security_group.web.id
  description       = "Allow outbound STARTTLS SMTP for student email alerts"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 587
  to_port           = 587
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "dns_udp_out" {
  security_group_id = aws_security_group.web.id
  description       = "Allow outbound DNS resolution to the Default VPC DNS resolver"
  cidr_ipv4         = data.aws_vpc.default.cidr_block
  from_port         = 53
  to_port           = 53
  ip_protocol       = "udp"
}

# -----------------------------------------------------------------------------
# Single EC2 VM (Free Tier, Default VPC Subnet, Single Public IP)
# -----------------------------------------------------------------------------

resource "aws_instance" "edusense" {
  ami                         = data.aws_ssm_parameter.ubuntu_ami.value
  instance_type               = var.instance_type
  subnet_id                   = local.default_subnet_id
  vpc_security_group_ids      = [aws_security_group.web.id]
  iam_instance_profile        = aws_iam_instance_profile.this.name
  associate_public_ip_address = true
  user_data_replace_on_change = false

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    swap_size_gb = var.swap_size_gb
    git_repo_url = var.git_repo_url
    git_branch   = var.git_branch
  })

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.root_volume_size
    encrypted             = true
    delete_on_termination = true

    tags = {
      Name = "${local.name_prefix}-root-ebs"
    }
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
    instance_metadata_tags      = "enabled"
  }

  tags = {
    Name = "${local.name_prefix}-vm"
  }
}
