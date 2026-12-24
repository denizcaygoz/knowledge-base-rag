"""Checks whether the services the application depends on are ready."""

import httpx2 as httpx
import psycopg
from pydantic import BaseModel

from app.db import vector_extension_version
from app.reranking import running_model
from app.settings import Settings


class ServiceStatus(BaseModel):
    ok: bool
    detail: str


class Health(BaseModel):
    database: ServiceStatus
    model: ServiceStatus
    reranker: ServiceStatus  # answers are possible without it, only a little worse


def check_database(settings: Settings) -> ServiceStatus:
    try:
        version = vector_extension_version(settings.database_conninfo)
    except psycopg.OperationalError:
        return ServiceStatus(ok=False, detail="Cannot connect to PostgreSQL")
    if version is None:
        return ServiceStatus(ok=False, detail="The pgvector extension is not enabled")
    return ServiceStatus(ok=True, detail=f"PostgreSQL with pgvector {version}")


def check_model(settings: Settings, client: httpx.Client) -> ServiceStatus:
    try:
        response = client.get(f"{settings.ollama_url}/api/tags", timeout=2)
        response.raise_for_status()
        downloaded = {model["name"] for model in response.json()["models"]}
    except (httpx.HTTPError, ValueError, KeyError):
        return ServiceStatus(ok=False, detail="Cannot connect to Ollama")
    needed = [settings.llm_model, settings.embedding_model]
    if missing := [name for name in needed if name not in downloaded]:
        return ServiceStatus(ok=False, detail=f"Not downloaded: {', '.join(missing)}")
    return ServiceStatus(ok=True, detail=", ".join(needed))


def check_reranker(settings: Settings, client: httpx.Client) -> ServiceStatus:
    if running_model(client, settings.reranker_url) == settings.reranker_file.stem:
        return ServiceStatus(ok=True, detail=settings.reranker_file.stem)
    return ServiceStatus(ok=False, detail="Not running, passages stay in the order of the search")
