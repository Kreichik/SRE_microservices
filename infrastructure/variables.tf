variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "instance_type" {
  description = "EC2 instance type (pick a free-tier eligible type if required)"
  type        = string
  default     = "t3.micro"
}

variable "ami_id" {
  description = "Optional Ubuntu AMI ID (region-specific). Leave empty to auto-select latest Ubuntu."
  type        = string
  default     = ""
}

variable "key_name" {
  description = "SSH key pair name to create/use in AWS"
  type        = string
}
