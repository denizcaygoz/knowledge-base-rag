import pytest

from app.settings import Settings


@pytest.fixture
def settings() -> Settings:
    """Settings that never read the local .env file and point at closed ports."""
    return Settings(
        _env_file=None,
        postgres_password="unused",
        postgres_port=1,
        ollama_url="http://ollama.test",
        llm_model="test-model:1b",
    )
