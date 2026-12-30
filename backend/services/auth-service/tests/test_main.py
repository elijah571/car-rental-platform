from importlib import import_module

from fastapi.testclient import TestClient

from app.core.database import get_db, get_optional_db
from app.main import app


main_module = import_module("app.main")
app.dependency_overrides[get_optional_db] = lambda: None
app.dependency_overrides[get_db] = lambda: None
client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Car Rental Auth Service is running"
    }


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "auth-service",
    }


def test_readiness_without_database(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "get_settings",
        lambda: type("Settings", (), {"database_configured": False})(),
    )

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "service": "auth-service",
        "database": "not_configured",
    }


def test_readiness_reports_database_failure(monkeypatch):
    class FailedConnection:
        async def __aenter__(self):
            raise OSError("database unavailable")

        async def __aexit__(self, *_):
            return False

    class FailedEngine:
        def connect(self):
            return FailedConnection()

    monkeypatch.setattr(
        main_module,
        "get_settings",
        lambda: type("Settings", (), {"database_configured": True})(),
    )
    monkeypatch.setattr(main_module, "get_engine", lambda: FailedEngine())

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "service": "auth-service",
        "database": "unavailable",
    }


def test_registration_rejects_invalid_request():
    response = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "short", "name": ""},
    )
    assert response.status_code == 422
