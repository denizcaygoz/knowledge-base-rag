# 0004: Run models with Ollama

Status: accepted, 2026-12-20

## Context

The LLM and the embedding model must run locally on an RTX 3070 with 8 GB of video memory, of which
the desktop already uses about 1.5 GB.

## Decision

Use Ollama for both models. The backend talks to it over HTTP on the same computer.

## Alternatives

| Option | For | Against |
|---|---|---|
| llama.cpp server | Full control over every setting | We would manage builds and model files ourselves |
| Hugging Face Transformers | Direct access to the models | Needs PyTorch and takes much more disk space |

## Model candidates

**LLM chosen on 2026-12-23: Qwen3.5 4B.** It had the best quality rating and passed every speed and
memory condition. The lead was small. Method and results are in `eval/llm_selection/README.md`.

**Embedding model chosen on 2026-12-23: Qwen3-Embedding 0.6B, on the graphics card.** Its lead over
nomic-embed-text was small too. Method and results are in `eval/search/README.md`.

| Type | Model | Download | Note |
|---|---|---:|---|
| LLM | Qwen3.5 4B, Q4_K_M | 3.3 GB | First choice, leaves room for context |
| LLM | Gemma 4 E4B, quantization-aware | 6.1 GB | Tight fit |
| LLM | Qwen3.5 9B, Q4_K_M | 6.6 GB | Probably does not fit completely, so part of it would run on the CPU |
| Embedding | Qwen3-Embedding 0.6B | 0.64 GB | Up to 32K tokens of input |
| Embedding | EmbeddingGemma | 0.62 GB | Up to 2K tokens of input; published under Google's own Gemma terms, not an open-source licence, so we did not test it |
| Embedding | nomic-embed-text v1.5 | 0.27 GB | Up to 2K tokens of input, Apache 2.0 |

The three LLMs and Qwen3-Embedding are published under Apache 2.0.

## Consequences

- Ollama [listens only on the local computer by default](https://docs.ollama.com/faq). We keep it
  that way and set `OLLAMA_NO_CLOUD=1`, so no request can reach a cloud model.
- With less than 24 GB of video memory, the [default context is 4K tokens](https://docs.ollama.com/context-length).
  We set the context explicitly and start with 8K.
- Ollama has no reranking endpoint. The reranking model runs in the `llama-server` that Ollama brings along, see
  [0010](0010-rerank-the-passages.md).
- Ollama keeps a loaded model on its device. After switching the embedding model between the graphics
  card and the processor, the change counts only when the model has been unloaded.
- Ollama keeps processed prompts in main memory, up to 8 GB by default. On our computer with 15 GiB this
  led to an out-of-memory stop. `LLAMA_ARG_CACHE_RAM=0` switches it off.
- Ollama adapts the batch size and the share on the graphics card to the free video memory. The rounding
  then differs a little, and some answers change. The backend sets a fixed batch size. The measurement
  starts only when both models are completely on the graphics card.
- The backend calls Ollama through one small module, so the runtime can be replaced.

Sources checked on 2026-12-20.
