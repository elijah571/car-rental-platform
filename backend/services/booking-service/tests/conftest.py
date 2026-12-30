import os

# Test-only signing secrets, so pytest runs without a .env file.
os.environ.setdefault("JWT_SECRET", "test-only-access-secret-not-for-production-000000")
os.environ.setdefault("JWT_REFRESH_SECRET", "test-only-refresh-secret-not-for-production-00000")
