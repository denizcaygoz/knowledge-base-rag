"""Checks whether the two services the application depends on are ready."""

import httpx2 as httpx
import psycopg
from pydantic import BaseModel

from app.db import vector_extension_version
from app.settings import Settings


class ServiceStatus(BaseModel):
    ok: bool
    detail: str


class Health(BaseModel):
    database: ServiceStatus
    model: ServiceStatus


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
    if settings.llm_model not in downloaded:
        return ServiceStatus(ok=False, detail=f"{settings.llm_model} is not downloaded")
    return ServiceStatus(ok=True, detail=settings.llm_model)
