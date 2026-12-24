from datetime import date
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

    # Orders the passages that the search has found. The backend starts it, see app/reranking.py.
    reranker_file: Path = (
        Path.home() / ".local" / "share" / "rerankers" / "bge-reranker-v2-m3-Q8_0.gguf"
    )
    reranker_url: str = "http://127.0.0.1:8099"

    top_k: int = 10  # passages that the language model receives
    # The fictional documents describe the company on this day, so it counts as "today".
    reference_date: date = date(2026, 6, 30)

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
