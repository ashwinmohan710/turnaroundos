#!/bin/bash
# Runs on the EC2 host, sent by the Deploy workflow through Systems Manager.
set -euo pipefail
REPO="$1"
SHA="$2"
REGION="$3"

cloud-init status --wait >/dev/null
mkdir -p /opt/turnaroundos
cd /opt/turnaroundos
curl -fsSL "https://raw.githubusercontent.com/$REPO/$SHA/deploy/compose.aws.yml" -o compose.yml

ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY="$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY"

BUCKET="$4"

umask 077
cat > .env <<ENV
IMAGE=$REGISTRY/turnaroundos:$SHA
AWS_REGION=$REGION
ARCHIVE_BUCKET=$BUCKET
ENV

docker compose pull --quiet
docker compose up -d --wait --wait-timeout 300 --remove-orphans
docker image prune -af
docker compose ps
free -m
