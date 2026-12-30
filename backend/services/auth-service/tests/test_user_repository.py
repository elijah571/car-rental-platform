from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.database import Base
from app.repositories import UserRepository


@pytest.mark.anyio
async def test_user_repository_create_lookup_and_activation():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    subject = str(uuid4())
    async with session_factory() as session:
        repository = UserRepository(session)
        user = await repository.create_user(
            auth_subject=subject,
            email="Renter@Example.com",
            full_name="Renter Example",
            password_hash="hashed-password",
            role="customer",
        )
        await session.commit()

        # Email is normalized and lookups are case-insensitive.
        assert user.email == "renter@example.com"
        assert await repository.get_by_email("RENTER@example.com") == user
        assert await repository.get_by_subject(subject) == user

        verified = await repository.set_email_verified("renter@example.com", True)
        await session.commit()
        assert verified is user
        assert verified.is_email_verified is True

        disabled = await repository.set_active(subject, False)
        await session.commit()
        assert disabled is user
        assert disabled.is_active is False
        assert await repository.set_active(str(uuid4()), False) is None

    await engine.dispose()


@pytest.mark.anyio
async def test_user_repository_enforces_unique_email():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        repository = UserRepository(session)
        await repository.create_user(
            auth_subject=str(uuid4()),
            email="renter@example.com",
            full_name="Renter",
            password_hash="hashed-password",
        )
        await session.commit()

        # A second account with the same (normalized) email must not be allowed.
        with pytest.raises(Exception):
            await repository.create_user(
                auth_subject=str(uuid4()),
                email="RENTER@example.com",
                full_name="Impostor",
                password_hash="hashed-password",
            )
            await session.commit()

    await engine.dispose()
