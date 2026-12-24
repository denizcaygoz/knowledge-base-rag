"""Turns texts into vectors with an embedding model that runs in Ollama."""

import httpx2 as httpx

# Questions and documents are written differently for every model. The formats come from the model
# cards. With the wrong format a model still answers, only worse, so an unknown model is an error.
FORMATS = {
    "qwen3-embedding": {
        "question": (
            "Instruct: Given a question from an employee, retrieve passages from company documents "
            "that answer the question\nQuery:{}"
        ),
        "document": "{}",
    },
    "nomic-embed-text": {
        "question": "search_query: {}",
        "document": "search_document: {}",
    },
}
BATCH_SIZE = 32
# Enough for the longest chunk. With the default, this small model takes so much video memory that
# the language model no longer fits next to it, and Ollama loads both again for every question.
CONTEXT_TOKENS = 2048


class Embedder:
    def __init__(self, client: httpx.Client, url: str, model: str, on_cpu: bool = False):
        family = model.split(":")[0]
        if family not in FORMATS:
            raise ValueError(f"No question and document format is known for {model}")
        self.client, self.url, self.model = client, url, model
        self.formats = FORMATS[family]
        self.on_cpu = on_cpu
        self.options = {"num_ctx": CONTEXT_TOKENS} | ({"num_gpu": 0} if on_cpu else {})

    def question(self, text: str) -> list[float]:
        return self._embed([self.formats["question"].format(text)])[0]

    def documents(self, texts: list[str]) -> list[list[float]]:
        inputs = [self.formats["document"].format(text) for text in texts]
        return [
            vector
            for start in range(0, len(inputs), BATCH_SIZE)
            for vector in self._embed(inputs[start : start + BATCH_SIZE])
        ]

    def _embed(self, inputs: list[str]) -> list[list[float]]:
        # Without "truncate": False, Ollama silently cuts off a text that is too long.
        body = {"model": self.model, "input": inputs, "truncate": False, "options": self.options}
        response = self.client.post(f"{self.url}/api/embed", json=body, timeout=120)
        response.raise_for_status()
        return response.json()["embeddings"]
