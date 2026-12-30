#!/usr/bin/env bash
set -euo pipefail

: "${AWS_REGION:?Set AWS_REGION}"
: "${FRONTEND_BUCKET:?Set FRONTEND_BUCKET to the private S3 bucket behind CloudFront}"
: "${CLOUDFRONT_DISTRIBUTION_ID:?Set CLOUDFRONT_DISTRIBUTION_ID}"
: "${VITE_AUTH_API_URL:?Set VITE_AUTH_API_URL}"
: "${VITE_CAR_API_URL:?Set VITE_CAR_API_URL}"
: "${VITE_BOOKING_API_URL:?Set VITE_BOOKING_API_URL}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
frontend_dir="$repo_root/frontend"

(
  cd "$frontend_dir"
  npm ci
  npm run build
)

aws s3 sync "$frontend_dir/dist/" "s3://${FRONTEND_BUCKET}/" --delete --region "$AWS_REGION"
aws cloudfront create-invalidation \
  --distribution-id "$CLOUDFRONT_DISTRIBUTION_ID" \
  --paths '/*' >/dev/null
echo "Uploaded frontend to s3://${FRONTEND_BUCKET} and requested a CloudFront invalidation."
