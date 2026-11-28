import pytest
from pydantic import ValidationError

from app.config import Settings

DB = "postgresql+asyncpg://chat:chat@localhost:5433/chat"
SECRET = "s" * 32
FERNET = "q3V1o0m1H0mZ4yq8Zk5mU2o7G9n6wXb3kL1cT4eR8sA="


def make(**overrides):
    values = {"database_url": DB, "secret_key": SECRET, "encryption_key": FERNET}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_valid_settings():
    s = make()
    assert s.secret_key == SECRET
    assert s.encryption_key == FERNET


@pytest.mark.parametrize("secret", ["", "short", "s" * 31])
def test_rejects_empty_or_short_secret_key(secret):
    with pytest.raises(ValidationError, match="secret_key"):
        make(secret_key=secret)


@pytest.mark.parametrize(
    "key",
    ["", "not base64!!", "c2hvcnQ=", "a" * 40],
)
def test_rejects_invalid_encryption_key(key):
    with pytest.raises(ValidationError, match="encryption_key"):
        make(encryption_key=key)
