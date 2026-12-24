"""Lets the language model in Ollama write an answer, piece by piece."""

import json
from collections.abc import Iterator
from dataclasses import dataclass

import httpx2 as httpx

CONTEXT_TOKENS = 8192
MAX_ANSWER_TOKENS = 600
# Without a fixed value, Ollama chooses it by the free video memory. The rounding differs a little
# between the values, and that was enough to change some answers.
BATCH_TOKENS = 512


class ModelError(RuntimeError):
    """The model could not finish its answer."""


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    answer_tokens: int
    cut_off: bool  # the answer reached the token limit


# Another value for one of these makes Ollama load the model again.
LOADING_OPTIONS = {"num_ctx": CONTEXT_TOKENS, "num_batch": BATCH_TOKENS}


class LanguageModel:
    def __init__(self, client: httpx.Client, url: str, model: str):
        self.client, self.url, self.model = client, url, model

    def load(self) -> None:
        """Loads the model before it is needed. Takes no time if it is loaded already."""
        body = {"model": self.model, "options": LOADING_OPTIONS}
        self.client.post(f"{self.url}/api/generate", json=body, timeout=60).raise_for_status()

    def write(
        self, messages: list[dict], max_tokens: int = MAX_ANSWER_TOKENS
    ) -> Iterator[str | Usage]:
        """Yields the answer in pieces, and at the end how many tokens were used."""
        body = {
            "model": self.model,
            "messages": messages,
            "think": False,
            # A prompt that is too long must be an error and never be shortened silently.
            "truncate": False,
            "options": {
                **LOADING_OPTIONS,
                "num_predict": max_tokens,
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
