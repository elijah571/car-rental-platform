# AWS deployment

This setup uses one ECS Fargate service for the existing combined backend image, Amazon RDS for PostgreSQL, ElastiCache for Redis, and AWS Amplify Hosting for the Vite frontend. The backend image includes all six APIs and Nginx path routing. ECS should run one task while the container-start migration loop is in use; running multiple copies can race migrations. The service can be split into separate ECS services before enabling horizontal scaling.

## AWS resources to create

Use one AWS region and a VPC with at least two Availability Zones. Create:

1. An ECR repository for `drivewell-backend`.
2. An ECS cluster and Fargate task definition using `backend/Dockerfile`, with a container port of `10000`, at least 1 vCPU and 2 GB memory, and `/health` as the load balancer health check. Put tasks in private subnets behind an internet-facing Application Load Balancer. Allow inbound task traffic only from the ALB security group.
3. An RDS PostgreSQL 16 database in private subnets. Allow port 5432 only from the ECS task security group. Keep automated backups enabled and use encryption at rest.
4. An ElastiCache Redis replication group in private subnets. Allow port 6379 only from the ECS task security group; enable in-transit encryption and use a `rediss://` connection URL if required by the selected Redis configuration.
5. A private S3 bucket and CloudFront distribution for the frontend. Configure the distribution's default root object and SPA error responses so unknown app paths return `/index.html` with status 200. Use Origin Access Control so the bucket is not public.
6. An Amplify Hosting app connected to this repository, with the app root set to `frontend`. `frontend/amplify.yml` supplies the build settings.

Configure the ECS task definition with environment values `NODE_ENV=production`, `PORT=10000`, `POSTGRES_HOST`, `POSTGRES_PORT=5432`, `POSTGRES_DB`, `REDIS_URL`, and `CORS_ALLOWED_ORIGINS`. Put `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET`, `JWT_REFRESH_SECRET`, `KYC_ENCRYPTION_KEY`, Stripe secret/webhook keys, SMTP credentials, and all internal service API keys in Secrets Manager and reference them from ECS container `secrets`. Use independent random values for the JWT and internal service keys. `KYC_ENCRYPTION_KEY` must remain stable across deployments because it decrypts stored verification documents.

Set service endpoints to the internal loopback URLs already supported by the combined image (`CAR_SERVICE_URL`, `BOOKING_SERVICE_URL`, `AUTH_SERVICE_URL`, `PAYMENT_SERVICE_URL`, `RECEIPT_SERVICE_URL`, and `NOTIFICATION_SERVICE_URL`). `backend/deploy/start.sh` runs each Alembic migration at container startup. Do not put the database on a public subnet or open its port to the internet.

Configure the app's SMTP variables for email delivery. If using Amazon SES, create SES SMTP credentials and use the SES SMTP endpoint; do not put AWS access keys in the task environment.

## Deploy the backend image

Create the ECR repository, ECS cluster, service, and an initial task definition first. The task definition image should point at the ECR repository. From the repository root, use an AWS CLI profile with ECR push and ECS update permissions:

```bash
AWS_REGION=us-east-1 \
ECR_REPOSITORY=123456789012.dkr.ecr.us-east-1.amazonaws.com/drivewell-backend \
ECS_CLUSTER=drivewell \
ECS_SERVICE=drivewell-backend \
TASK_DEFINITION_FAMILY=drivewell-backend \
bash infra/aws/deploy-backend.sh
```

The script builds with the backend directory as the Docker context, pushes both a commit-tagged image and `latest`, and asks ECS to roll out the task definition. Set the task definition image to the repository's `latest` tag once; ECS pulls the updated image during the forced deployment. The commit tag is retained for traceability and rollback. The service-stability wait reports a failed rollout instead of silently finishing.

## Deploy the frontend

In Amplify, set these Production environment variables to the public ALB URL (or its custom domain):

| Name | Example |
| --- | --- |
| `VITE_AUTH_API_URL` | `https://api.example.com/api/auth` |
| `VITE_CAR_API_URL` | `https://api.example.com/api/cars` |
| `VITE_BOOKING_API_URL` | `https://api.example.com/api/bookings` |
| `VITE_STRIPE_PUBLISHABLE_KEY` | `pk_live_...` |

These values are embedded in the browser bundle. Only public API URLs and the Stripe publishable key belong here. Set backend `CORS_ALLOWED_ORIGINS` to the exact HTTPS Amplify/custom-domain origin, without a trailing slash.

For a manually managed build and an existing private bucket/CloudFront distribution, run:

```bash
AWS_REGION=us-east-1 \
FRONTEND_BUCKET=drivewell-web-prod \
CLOUDFRONT_DISTRIBUTION_ID=E123EXAMPLE \
VITE_AUTH_API_URL=https://api.example.com/api/auth \
VITE_CAR_API_URL=https://api.example.com/api/cars \
VITE_BOOKING_API_URL=https://api.example.com/api/bookings \
VITE_STRIPE_PUBLISHABLE_KEY=pk_live_example \
bash infra/aws/deploy-frontend.sh
```

The script builds from the environment and syncs `frontend/dist` to S3. Prefer Amplify for routine frontend deploys; the script is useful for an existing S3/CloudFront pipeline.

## Before launch

- Set Stripe's production webhook endpoint to `https://<api-host>/api/payments/webhooks/stripe` and store its signing secret in Secrets Manager.
- Verify `/health`, `/ready`, email verification, a test booking/payment, Stripe webhook delivery, and encrypted KYC upload/review through the public HTTPS hostname.
- Configure an ACM certificate and Route 53 DNS for the ALB and frontend custom domains. For CloudFront, its ACM certificate must be in `us-east-1`.
- Set ECS task and execution roles separately: the execution role pulls ECR images and reads referenced Secrets Manager values; the task role receives only application permissions such as SES sending.
- Enable ALB access logs, ECS/CloudWatch log retention, RDS backups, and alarms for unhealthy targets, task restarts, database storage, and database connections.
