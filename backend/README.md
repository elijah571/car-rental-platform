# Backend

This directory contains the Python 3.12 / FastAPI microservices and the shared platform security package.

## Services

| Service | Responsibility | Local URL |
| --- | --- | --- |
| `services/auth-service` | Local JWT identity, email verification, KYC, and support | `http://127.0.0.1:8000` |
| `services/booking-service` | Availability, booking holds, and lifecycle | `http://127.0.0.1:8001` |
| `services/car-service` | Vehicle inventory | `http://127.0.0.1:8002` |
| `services/notification-service` | Email notification delivery | `http://127.0.0.1:8003` |
| `services/payment-service` | Stripe PaymentIntents and verified webhooks | `http://127.0.0.1:8004` |
| `services/receipt-service` | Historical rental ticket snapshots | `http://127.0.0.1:8005` |

Start the complete backend from the repository root with `docker compose up --build`. For an individual service, change into its `services/<name>` directory and use `uv sync --locked`, then `uv run --locked uvicorn app.main:app --reload --port <port>`. Set database and integration configuration in the root `.env` file.

## Deploying all services as one Render Web Service

The root-level [`render.yaml`](../render.yaml) Blueprint is the recommended path: it provisions the single backend Web Service, a managed PostgreSQL database, and a managed Key Value (Redis) instance, and generates the JWT/API-key/KYC secrets automatically. In Render choose **New → Blueprint**, point it at this repository, then fill in the `sync: false` variables (CORS, Stripe, SMTP, admin emails) in the dashboard.

The root-level [`Dockerfile`](Dockerfile) builds a single container that runs all six services behind an Nginx reverse proxy. To deploy it manually instead of via the Blueprint, set **Root Directory** to `backend`, **Dockerfile Path** to `./Dockerfile`, and **Docker Build Context Directory** to `.`. Render routes public traffic to the container's `PORT`; the proxy maps `/api/auth`, `/api/cars`, `/api/bookings`, `/api/payments`, `/api/receipts`, and `/api/notifications` to their services. Because all six services run inside one container, the container needs roughly 1 GB of memory (the Blueprint requests the `standard` plan); `starter` (512 MB) will likely OOM.

Create or select a Render PostgreSQL database in the same region as the Web Service. Add `DATABASE_URL` using the database's **Internal Database URL** (not `localhost`, port `5433`, or the external URL). The application runs database migrations during container startup, so the service cannot start without a reachable database. Also configure `REDIS_URL`, the signing secrets (`JWT_SECRET`, `JWT_REFRESH_SECRET`, `KYC_ENCRYPTION_KEY`), the internal service API keys, Stripe settings, and email settings. Set `CORS_ALLOWED_ORIGINS` to a comma-separated list of allowed frontend origins (scheme and hostname only, no trailing slash) — the exact Vercel site origin. Keep `AUTH_ALLOW_DEV_VERIFICATION_CODE=false` in production.

For Vercel, set `VITE_AUTH_API_URL`, `VITE_CAR_API_URL`, and `VITE_BOOKING_API_URL` to `https://<render-host>/api/auth`, `https://<render-host>/api/cars`, and `https://<render-host>/api/bookings` respectively, plus `VITE_STRIPE_PUBLISHABLE_KEY`. All three API URLs use the same Render host.

The shared platform token validation code is in `shared/platform-security`. GitHub Actions installs each service from its lockfile, applies migrations, checks Alembic alignment, and runs tests.

For local UI development, the ten supplied sample vehicle records can be added idempotently with `uv run --project . python ../../scripts/seed_demo_vehicles.py` from `services/car-service`.
