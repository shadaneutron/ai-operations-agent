from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Wasl Ops API"
    database_url: str = "sqlite:///./wasl_ops.db"
    jwt_secret: str = Field(default="local-development-secret-change-me-please", min_length=32)
    jwt_expire_minutes: int = 60 * 12
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional. The deterministic local provider is used when these are empty.
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    # "hashing" is the zero-download default. Set to "sentence-transformers"
    # after installing requirements-embeddings.txt for transformer embeddings.
    embedding_provider: str = "hashing"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
