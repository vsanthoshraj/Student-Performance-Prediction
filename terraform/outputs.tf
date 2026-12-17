output "instance_id" {
  description = "EC2 instance ID of the EduSense VM."
  value       = aws_instance.edusense.id
}

output "public_ip" {
  description = "Single public IPv4 address assigned directly to the EC2 VM."
  value       = aws_instance.edusense.public_ip
}

output "staff_portal_url" {
  description = "EduSense Staff & Admin Dashboard URL."
  value       = "http://${aws_instance.edusense.public_ip}/"
}

output "student_portal_url" {
  description = "EduSense Student Portal URL."
  value       = "http://${aws_instance.edusense.public_ip}/student"
}

output "vpc_id" {
  description = "Default VPC ID used for deployment."
  value       = data.aws_vpc.default.id
}

output "subnet_id" {
  description = "Default VPC public subnet ID where the VM is launched."
  value       = local.default_subnet_id
}

output "security_group_id" {
  description = "Security group ID attached to the EC2 VM."
  value       = aws_security_group.web.id
}

output "ssm_connect_command" {
  description = "AWS CLI command to open a shell on the VM via SSM Session Manager (no SSH port required)."
  value       = "aws ssm start-session --target ${aws_instance.edusense.id} --region ${var.aws_region} --profile ${coalesce(var.aws_profile, "Leo-Das")}"
}
