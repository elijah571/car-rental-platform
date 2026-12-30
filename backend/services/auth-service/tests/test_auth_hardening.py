import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import seed_admin as seed_module
from app.api import auth as auth_api
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import create_app
from app.repositories import UserRepository

EMAIL = "admin@example.com"
PASSWORD = "SecurePass123!"
STRONG = "x" * 48


class FakeRedis:
    def __init__(self):
        self.data = {}
        self.ttl = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, *, ex, nx=False):
        if nx and key in self.data:
            return None
        self.data[key], self.ttl[key] = value, ex
        return "OK"

    async def incr(self, key):
        self.data[key] = str(int(self.data.get(key, 0)) + 1)
        return int(self.data[key])

    async def expire(self, key, seconds):
        self.ttl[key] = seconds

    async def delete(self, *keys):
        for key in keys:
            self.data.pop(key, None)

    async def sadd(self, key, value):
        self.data.setdefault(key, set()).add(value)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def env(monkeypatch, tmp_path):
    url = f"sqlite+aiosqlite:///{tmp_path}/auth.db"
    monkeypatch.setenv("JWT_SECRET", STRONG)
    monkeypatch.setenv("JWT_REFRESH_SECRET", STRONG)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("PLATFORM_ADMIN_EMAILS", EMAIL)
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("NODE_ENV", "development")
    monkeypatch.setenv("AUTH_ALLOW_DEV_VERIFICATION_CODE", "true")
    get_settings.cache_clear()
    engine = create_async_engine(url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db():
        async with sessions() as session:
            yield session

    redis = FakeRedis()
    monkeypatch.setattr(auth_api, "get_redis", lambda: redis)
    app = create_app()
    app.dependency_overrides[get_db] = override_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client, sessions, redis
    await engine.dispose()
    get_settings.cache_clear()


async def _login(client, password=PASSWORD):
    return await client.post("/auth/login", json={"email": EMAIL, "password": password})


async def _role(sessions):
    async with sessions() as session:
        return (await UserRepository(session).get_by_email(EMAIL)).role


@pytest.mark.anyio
async def test_registering_an_admin_email_is_refused(env):
    client, sessions, _ = env
    response = await client.post("/auth/register", json={"email": EMAIL, "password": PASSWORD, "name": "A"})
    assert response.status_code == 409
    async with sessions() as session:
        assert await UserRepository(session).get_by_email(EMAIL) is None


@pytest.mark.anyio
async def test_seed_admin_still_creates_an_admin(env):
    client, sessions, _ = env
    await seed_module.seed_admin(EMAIL, PASSWORD)
    assert await _role(sessions) == "platform-admin"
    assert (await _login(client)).status_code == 200


@pytest.mark.anyio
async def test_login_blocks_the_eleventh_attempt(env):
    client, _, redis = env
    await seed_module.seed_admin(EMAIL, PASSWORD)
    assert [(await _login(client, "wrong")).status_code for _ in range(11)] == [401] * 10 + [429]
    assert (await _login(client)).status_code == 429
    assert redis.ttl[f"auth:login-attempts:{EMAIL}"] == 900


@pytest.mark.anyio
async def test_successful_login_clears_the_counter(env):
    client, _, redis = env
    await seed_module.seed_admin(EMAIL, PASSWORD)
    for _ in range(9):
        await _login(client, "wrong")
    assert (await _login(client)).status_code == 200
    assert f"auth:login-attempts:{EMAIL}" not in redis.data


@pytest.mark.parametrize("name", ["JWT_SECRET", "JWT_REFRESH_SECRET"])
@pytest.mark.parametrize("value", ["tiny-pw", "replace_with_a_random_secret_at_least_32_characters"])
def test_weak_secrets_stop_startup(monkeypatch, name, value):
    monkeypatch.setenv("JWT_SECRET", STRONG)
    monkeypatch.setenv("JWT_REFRESH_SECRET", STRONG)
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError) as error:
        Settings()
    assert value not in str(error.value)


def test_kyc_documents_stay_readable_after_adding_a_dedicated_key(monkeypatch):
    from app.api.kyc import _fernet

    monkeypatch.setenv("JWT_SECRET", STRONG)
    monkeypatch.setenv("JWT_REFRESH_SECRET", STRONG)
    monkeypatch.setenv("KYC_ENCRYPTION_KEY", "")
    get_settings.cache_clear()
    old_document = _fernet().encrypt(b"licence")
    monkeypatch.setenv("KYC_ENCRYPTION_KEY", "k" * 48)
    get_settings.cache_clear()
    assert _fernet().decrypt(old_document) == b"licence"
    new_document = _fernet().encrypt(b"passport")
    monkeypatch.setenv("JWT_SECRET", "y" * 48)
    get_settings.cache_clear()
    assert _fernet().decrypt(new_document) == b"passport"
    get_settings.cache_clear()
