"""Puts the passages that the search has found into a better order.

The search compares vectors that were made separately, so it is fast but knows only the general
meaning. A reranking model reads the question together with one passage and says how well they fit.
That is more exact, but too slow for all passages, so it reads only the first ones.
"""

import logging
import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import httpx2 as httpx

from app.chunking import text_to_embed
from app.search import Passage

CANDIDATES = 30  # passages that the model reads
TOKENS_PER_PASSAGE = 1024  # room for the longest chunk and the question
AT_ONCE = 8
IDLE_SECONDS = 300  # afterwards the model frees its video memory, as the models in Ollama do
START_SECONDS = 30

log = logging.getLogger("uvicorn.error")


class Reranker:
    def __init__(self, client: httpx.Client, url: str, model: str):
        self.client, self.url, self.model = client, url, model

    def scores(self, question: str, texts: list[str]) -> list[float]:
        """One number per text. Only the order has a meaning, the numbers are not percentages."""
        if not texts:
            return []
        body = {"model": self.model, "query": question, "documents": texts}
        response = self.client.post(f"{self.url}/v1/rerank", json=body, timeout=30)
        response.raise_for_status()
        found = {item["index"]: item["relevance_score"] for item in response.json()["results"]}
        return [found[number] for number in range(len(texts))]

    def order(self, question: str, passages: list[Passage]) -> list[Passage]:
        """The best passage first. At a tie the order of the search stays."""
        texts = [text_to_embed(passage.title, passage) for passage in passages]
        scores = self.scores(question, texts)
        places = sorted(range(len(passages)), key=lambda place: -scores[place])
        return [replace(passages[place], found_at=place + 1) for place in places]


def running_model(client: httpx.Client, url: str) -> str | None:
    try:
        response = client.get(f"{url}/v1/models", timeout=2)
        response.raise_for_status()
        return response.json()["data"][0]["id"]
    except (httpx.HTTPError, ValueError, LookupError):
        return None


@contextmanager
def reranking_server(file: Path, url: str, at_once: int = AT_ONCE) -> Iterator[bool]:
    """Runs a reranking model in the `llama-server` that comes with Ollama, because Ollama itself
    cannot rerank. Yields False if that is not possible. The search then works without it."""
    model = file.stem

    def is_ready() -> bool:
        with httpx.Client() as client:
            return running_model(client, url) == model

    if is_ready():  # left over from a backend that was killed
        yield True
        return
    ollama = shutil.which("ollama")
    library = Path(ollama).resolve().parents[1] / "lib" / "ollama" if ollama else None
    if not file.is_file() or not library or not (library / "llama-server").is_file():
        log.warning("No reranking: %s or the model server of Ollama is missing", file)
        yield False
        return
    address = httpx.URL(url)
    environment = dict(os.environ)
    if (library / "cuda_v13").is_dir():
        environment |= {
            "LD_LIBRARY_PATH": f"{library}:{library / 'cuda_v13'}",
            "GGML_BACKEND_PATH": str(library / "cuda_v13" / "libggml-cuda.so"),
        }
    options = {
        "--model": file,
        "--alias": model,
        "--host": address.host,
        "--port": address.port,
        "--ctx-size": TOKENS_PER_PASSAGE * at_once,
        "--parallel": at_once,
        "--batch-size": TOKENS_PER_PASSAGE,
        "--ubatch-size": TOKENS_PER_PASSAGE,
        "--gpu-layers": 99,
        "--cache-ram": 0,
        "--sleep-idle-seconds": IDLE_SECONDS,
    }
    # Without --no-slots, every program on this computer could read the latest passages.
    command = [library / "llama-server", "--rerank", "--offline", "--no-webui", "--no-slots"]
    command += [str(part) for option in options.items() for part in option]
    process = subprocess.Popen(  # noqa: S603
        command, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        end = time.monotonic() + START_SECONDS
        while not (ready := is_ready()) and process.poll() is None and time.monotonic() < end:
            time.sleep(0.2)
        if not ready:
            log.warning("No reranking: the model server did not start with %s", file)
        yield ready
    finally:
        process.terminate()
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()
