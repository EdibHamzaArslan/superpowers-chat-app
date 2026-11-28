from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str
    encryption_key: str
    cookie_secure: bool = False
    ollama_base_url: str = "http://ollama:11434"
    ollama_default_model: str = "llama3.2:3b"
    max_upload_mb: int = 20
    context_char_budget: int = 24000
    embedding_cache_dir: str = "/models"


@lru_cache
def get_settings() -> Settings:
    return Settings()
