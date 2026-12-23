from collections.abc import Iterator
from typing import Annotated

import httpx2 as httpx
from fastapi import Depends, FastAPI

from app.health import Health, check_database, check_model
from app.settings import Settings, get_settings

app = FastAPI(title="Brackenlane Knowledge Base")


def get_http_client() -> Iterator[httpx.Client]:
    with httpx.Client() as client:
        yield client


@app.get("/api/health")
def health(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.Client, Depends(get_http_client)],
) -> Health:
    return Health(database=check_database(settings), model=check_model(settings, client))
