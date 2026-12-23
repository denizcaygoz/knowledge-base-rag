from functools import lru_cache
from pathlib import Path

from psycopg.conninfo import make_conninfo
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Reads environment variables first, then the .env file in the repository root."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    postgres_password: SecretStr
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433
    postgres_user: str = "kb"
    postgres_db: str = "kb"

    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen3.5:4b-q4_K_M"
    embedding_model: str = "qwen3-embedding:0.6b"
    embedding_on_cpu: bool = False

    @property
    def database_conninfo(self) -> str:
        return make_conninfo(
            host=self.postgres_host,
            port=self.postgres_port,
            user=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            dbname=self.postgres_db,
            connect_timeout=2,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
