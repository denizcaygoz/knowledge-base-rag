"""Lets the language model in Ollama write an answer, piece by piece."""

import json
from collections.abc import Iterator
from dataclasses import dataclass

import httpx2 as httpx

CONTEXT_TOKENS = 8192
MAX_ANSWER_TOKENS = 600


class ModelError(RuntimeError):
    """The model could not finish its answer."""


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    answer_tokens: int
    cut_off: bool  # the answer reached the token limit


class LanguageModel:
    def __init__(self, client: httpx.Client, url: str, model: str):
        self.client, self.url, self.model = client, url, model

    def write(self, messages: list[dict]) -> Iterator[str | Usage]:
        """Yields the answer in pieces, and at the end how many tokens were used."""
        body = {
            "model": self.model,
            "messages": messages,
            "think": False,
            # A prompt that is too long must be an error and never be shortened silently.
            "truncate": False,
            "options": {
                "num_ctx": CONTEXT_TOKENS,
                "num_predict": MAX_ANSWER_TOKENS,
                # Always the most likely word, so that a measurement can be repeated.
                "temperature": 0,
                "seed": 1,
            },
        }
        with self.client.stream("POST", f"{self.url}/api/chat", json=body, timeout=120) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                event = json.loads(line)
                if "error" in event:
                    raise ModelError(event["error"])
                if piece := event["message"]["content"]:
                    yield piece
                if event["done"]:
                    yield Usage(
                        event["prompt_eval_count"],
                        event["eval_count"],
                        event.get("done_reason") == "length",
                    )
                    return
        raise ModelError("Ollama stopped before the answer was complete")
