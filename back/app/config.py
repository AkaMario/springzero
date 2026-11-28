"""Configuración del backend, leída de variables de entorno (y de .env en local)."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # Base de datos (camino caliente de la memoria)
    database_url: SecretStr = SecretStr("postgresql://springzero:springzero@localhost:5433/springzero")
    db_pool_min: int = Field(default=1, ge=1)
    db_pool_max: int = Field(default=10, ge=1)
    db_statement_timeout_ms: int = Field(default=5000, ge=100)

    # Modelo (endpoint compatible con OpenAI, plan D-10)
    google_api_key: SecretStr = SecretStr("")
    google_model: str = "gemini-2.5-flash"
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"

    # Agentes externos (MCP)
    memory_user_id: str = "demo"

    # Trino (analítica, fuera del camino caliente)
    trino_host: str = "localhost"
    trino_port: int = 8080
    trino_user: str = "springzero"

    # HTTP
    cors_origins: str = "*"  # lista separada por comas
    admin_token: SecretStr = SecretStr("")  # vacío = endpoints de administración desactivados

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
