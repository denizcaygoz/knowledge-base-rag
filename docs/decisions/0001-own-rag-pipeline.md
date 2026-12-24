# 0001: Write our own RAG pipeline

Status: accepted, 2026-12-20

## Context

The pipeline is short: embed the question, search, build a prompt, call the model, check the
citations. A main goal of the project is to understand each of these steps.

## Decision

Write the pipeline in plain Python, without a RAG framework.

## Alternatives

| Option | For | Against |
|---|---|---|
| LangChain, LlamaIndex | Fast start, widely known | Hides the steps we want to learn; harder to debug |
| LangGraph | Good for branching, multi-step agents | Our flow has no branches |

## Consequences

- We write and test more code ourselves.
- Every step can be measured and replaced separately.
- Someone who knows a framework has to read our code once. It is small, about 2,000 lines.
- We reconsider if the flow needs branching or several tools.
