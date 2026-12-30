#!/usr/bin/env bash
# Start the combined backend image and check that every service is really ready.
# Needs PostgreSQL and Redis on this machine; override the URLs below if needed.
set -euo pipefail

image="${1:?Usage: smoke_test_image.sh IMAGE}"
name="drivewell-smoke-$$"
base="http://127.0.0.1:10000"
database_url="${DATABASE_URL:-postgresql://car_rental_ci:ci_test_password@127.0.0.1:5432/car_rental_ci}"
redis_url="${REDIS_URL:-redis://127.0.0.1:6379/0}"

random_secret() { openssl rand -hex 32; }

finish() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "--- container logs ---"
    docker logs --tail 150 "$name" 2>&1 || true
  fi
  docker rm -f "$name" >/dev/null 2>&1 || true
  exit "$status"
}
trap finish EXIT

fail() { echo "FAIL: $1"; exit 1; }

docker run -d --name "$name" --network host \
  -e PORT=10000 \
  -e NODE_ENV=production \
  -e DATABASE_URL="$database_url" \
  -e REDIS_URL="$redis_url" \
  -e JWT_SECRET="$(random_secret)" \
  -e JWT_REFRESH_SECRET="$(random_secret)" \
  -e KYC_ENCRYPTION_KEY="$(random_secret)" \
  -e AUTH_SERVICE_API_KEY="$(random_secret)" \
  -e PAYMENT_SERVICE_API_KEY="$(random_secret)" \
  -e PAYMENT_TO_BOOKING_API_KEY="$(random_secret)" \
  -e RECEIPT_SERVICE_API_KEY="$(random_secret)" \
  -e NOTIFICATION_SERVICE_API_KEY="$(random_secret)" \
  "$image" >/dev/null

request() { curl --noproxy 127.0.0.1 -s -o /dev/null -w '%{http_code}' --max-time 5 "$@" || true; }

wait_for() {
  for _ in $(seq 1 60); do
    [ "$(request "$1")" = 200 ] && { echo "ok: $2"; return; }
    [ "$(docker inspect -f '{{.State.Running}}' "$name")" = true ] || fail "the container stopped"
    sleep 2
  done
  fail "$2 was not ready in time"
}

wait_for "$base/health" "nginx and public health check"
for entry in auth:8000 booking:8001 car:8002 notification:8003 payment:8004 receipt:8005; do
  wait_for "http://127.0.0.1:${entry#*:}/ready" "${entry%%:*}-service is ready"
done

[ "$(request "$base/api/cars")" = 200 ] || fail "/api/cars is not routed to car-service"
echo "ok: /api/cars route"

# An unknown account must get 401. This proves nginx, PostgreSQL and Redis work together.
code="$(request -H 'Content-Type: application/json' -d '{"email":"nobody@example.com","password":"wrong"}' "$base/api/auth/login")"
[ "$code" = 401 ] || fail "login returned $code instead of 401"
echo "ok: login route"

# supervisord reports STARTING until a process has stayed up for a few seconds.
services=""
for _ in $(seq 1 15); do
  services="$(docker exec "$name" supervisorctl status || true)"
  [ "$(grep -c RUNNING <<<"$services" || true)" = 7 ] && break
  sleep 2
done
[ "$(grep -c RUNNING <<<"$services" || true)" = 7 ] || fail "some processes are not running: $services"
echo "ok: all 7 processes are running"

# /proc is used because the slim image has no ps command.
docker exec "$name" python -c '
import pathlib, sys
owners = []
for path in pathlib.Path("/proc").glob("[0-9]*"):
    try:
        args = (path / "cmdline").read_bytes().split(b"\0")
        if len(args) > 2 and args[1].endswith(b"/uvicorn"):
            owners.append(path.stat().st_uid)
    except OSError:
        pass
sys.exit(0 if len(owners) == 6 and 0 not in owners else f"service process owners: {owners}")
' || fail "a service is running as root"
echo "ok: services do not run as root"
echo "Image check passed."
