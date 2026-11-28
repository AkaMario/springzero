"""Configuración del backend, leída de variables de entorno (y de .env en local)."""

from functools import lru_cache
from pathlib import Path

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
    memory_user_id: str = "admin"

    # Trino (analítica, fuera del camino caliente)
    trino_host: str = "localhost"
    trino_port: int = 8080
    trino_user: str = "springzero"

    # MinIO (fotos de rostros)
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "springzero"
    minio_secret_key: SecretStr = SecretStr("")
    minio_bucket: str = "springzero"
    minio_secure: bool = False

    # Rostros
    faces_enabled: bool = False  # compose lo activa; sin MinIO/Trino el reinicio no depende de ellos
    face_models_dir: str = str(Path(__file__).resolve().parent.parent / "models")
    face_min_score: float = Field(default=0.85, ge=0, le=1)  # confianza mínima de que hay una cara
    face_match_threshold: float = Field(default=0.363, ge=-1, le=1)  # coseno SFace recomendado por OpenCV
    face_max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)

    # HTTP
    cors_origins: str = "*"  # lista separada por comas
    admin_token: SecretStr = SecretStr("")  # vacío = endpoints de administración desactivados

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
