# Single-host deployment: one EC2 instance running Docker Compose, with the event log archived to S3.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "allowed_cidr" {
  description = "Network allowed to reach the dashboard, for example your own IP as x.x.x.x/32."
  type        = string
}

variable "repository_url" {
  type    = string
  default = "https://github.com/ashwinmohan710/turnaroundos.git"
}

data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

data "aws_vpc" "default" {
  default = true
}

resource "aws_s3_bucket" "events" {
  bucket_prefix = "turnaroundos-events-"
}

resource "aws_s3_bucket_public_access_block" "events" {
  bucket                  = aws_s3_bucket.events.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_role" "app" {
  name_prefix = "turnaroundos-"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "archive" {
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "s3:PutObject", Resource = "${aws_s3_bucket.events.arn}/logs/*" }]
  })
}

resource "aws_iam_instance_profile" "app" {
  name_prefix = "turnaroundos-"
  role        = aws_iam_role.app.name
}

resource "aws_security_group" "app" {
  name_prefix = "turnaroundos-"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = [var.allowed_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "app" {
  ami                    = data.aws_ssm_parameter.ami.value
  instance_type          = "t3.small"
  iam_instance_profile   = aws_iam_instance_profile.app.name
  vpc_security_group_ids = [aws_security_group.app.id]

  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  user_data = <<-EOT
    #!/bin/bash
    set -eux
    dnf install -y docker git
    systemctl enable --now docker
    mkdir -p /usr/local/lib/docker/cli-plugins
    curl -fsSL https://github.com/docker/compose/releases/download/v2.31.0/docker-compose-linux-x86_64 -o /usr/local/lib/docker/cli-plugins/docker-compose
    curl -fsSL https://github.com/docker/buildx/releases/download/v0.19.3/buildx-v0.19.3.linux-amd64 -o /usr/local/lib/docker/cli-plugins/docker-buildx
    chmod +x /usr/local/lib/docker/cli-plugins/*
    git clone ${var.repository_url} /opt/turnaroundos
    cd /opt/turnaroundos
    cat > docker-compose.override.yml <<YAML
    services:
      app:
        restart: always
        ports: ["80:8000"]
        environment:
          ARCHIVE_BUCKET: ${aws_s3_bucket.events.bucket}
          AWS_DEFAULT_REGION: ${var.region}
    YAML
    docker compose up -d --build
  EOT

  tags = { Name = "turnaroundos" }
}

output "dashboard_url" {
  value = "http://${aws_instance.app.public_ip}"
}
