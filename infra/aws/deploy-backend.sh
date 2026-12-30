#!/usr/bin/env bash
set -euo pipefail

: "${AWS_REGION:?Set AWS_REGION}"
: "${ECR_REPOSITORY:?Set ECR_REPOSITORY to the ECR repository URI without a tag}"
: "${ECS_CLUSTER:?Set ECS_CLUSTER}"
: "${ECS_SERVICE:?Set ECS_SERVICE}"
: "${TASK_DEFINITION_FAMILY:?Set TASK_DEFINITION_FAMILY to the registered ECS task definition family}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
account_id="$(aws sts get-caller-identity --query Account --output text)"
registry="${ECR_REPOSITORY%%/*}"
image_tag="${IMAGE_TAG:-$(git -C "$repo_root" rev-parse --short HEAD)}"

if [[ "$registry" != "${account_id}.dkr.ecr.${AWS_REGION}.amazonaws.com" ]]; then
  echo "ECR_REPOSITORY must belong to the active AWS account and AWS_REGION." >&2
  exit 1
fi

aws ecr get-login-password --region "$AWS_REGION" \
  | docker login --username AWS --password-stdin "$registry"
docker build \
  -f "$repo_root/backend/Dockerfile" \
  -t "${ECR_REPOSITORY}:${image_tag}" \
  -t "${ECR_REPOSITORY}:latest" \
  "$repo_root/backend"
docker push "${ECR_REPOSITORY}:${image_tag}"
docker push "${ECR_REPOSITORY}:latest"

aws ecs update-service \
  --region "$AWS_REGION" \
  --cluster "$ECS_CLUSTER" \
  --service "$ECS_SERVICE" \
  --task-definition "$TASK_DEFINITION_FAMILY" \
  --force-new-deployment >/dev/null
aws ecs wait services-stable --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --services "$ECS_SERVICE"
echo "Requested ECS rollout for ${ECR_REPOSITORY}:${image_tag} (also published as latest)."
