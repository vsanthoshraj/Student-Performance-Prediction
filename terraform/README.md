# EduSense Single-VM Free Tier Terraform Deployment

Deploys EduSense (`Student-Performance-Prediction`) onto a **single EC2 VM** inside your **AWS Default VPC** with **only one public IP** and no paid VPC extras (no NAT Gateway, no ALB, no RDS).

## Architecture

- **Account / Profile**: `Leo-Das` (`ap-south-1` default)
- **Networking**: Default VPC, single default public subnet, `associate_public_ip_address = true` (single public IPv4)
- **Compute**: `t3.micro` (Free Tier eligible, 2 vCPU / 1 GiB RAM) + 4 GiB swap file (`user_data.sh.tftpl`)
- **Storage**: 20 GiB `gp3` root EBS volume, KMS/AES-256 encrypted (`encrypted = true`)
- **Security**:
  - Port `80/tcp` open to `allowed_http_cidrs` for the NGINX Gateway
  - Port `22/tcp` closed by default — access via **AWS SSM Session Manager** (`AmazonSSMManagedInstanceCore`)
  - IMDSv2 enforced (`http_tokens = "required"`)

## Usage

```bash
cd terraform
terraform fmt -check
terraform init
terraform validate
eval "$(aws configure export-credentials --profile Leo-Das --format env)"
terraform plan -out=tfplan
# Review the plan output, then apply:
terraform apply tfplan
```

## Deploying Local Code Updates

Because uncommitted workspace changes are not yet pushed to GitHub (`git_repo_url` defaults to `""`), after `terraform apply` completes and the VM finishes installing Docker (~2 minutes), push the local app directly via SSM or run `git push` and pass `-var="git_repo_url=..."`.
