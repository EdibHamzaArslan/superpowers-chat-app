import base64
import binascii
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=32)
    encryption_key: str

    @field_validator("encryption_key")
    @classmethod
    def _valid_fernet_key(cls, v: str) -> str:
        try:
            ok = len(base64.urlsafe_b64decode(v)) == 32
        except (binascii.Error, ValueError):
            ok = False
        if not ok:
            raise ValueError("must be a Fernet key (urlsafe base64 of 32 bytes, 44 chars)")
        return v

    cookie_secure: bool = False
    ollama_base_url: str = "http://ollama:11434"
    ollama_default_model: str = "llama3.2:3b"
    max_upload_mb: int = 20
    context_char_budget: int = 24000
    embedding_cache_dir: str = "/models"


@lru_cache
def get_settings() -> Settings:
    return Settings()
