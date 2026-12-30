import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize("value", ["tiny-pw", "replace_with_a_random_secret_at_least_32_characters"])
def test_weak_jwt_secret_stops_startup(monkeypatch, value):
    monkeypatch.setenv("JWT_SECRET", value)
    with pytest.raises(ValidationError) as error:
        Settings()
    assert value not in str(error.value)


def test_strong_jwt_secret_is_accepted(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 48)
    assert Settings().jwt_secret.get_secret_value() == "x" * 48
