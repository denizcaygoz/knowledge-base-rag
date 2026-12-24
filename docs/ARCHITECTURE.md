# Architecture

Status: design approved on 2026-12-20 and implemented. Other chunk sizes, keyword search and reranking were tested on
2026-12-24, and only reranking was added.

The system answers questions from 28 internal PDFs. It runs on one computer and needs no internet
connection once the models are downloaded.

## Components

| Component | Job | Decision |
|---|---|---|
| React app | Chat, document list, PDF viewer, role switcher, Retrieval Inspector | [0005](decisions/0005-fastapi-and-react.md) |
| FastAPI backend | Sessions, permissions, RAG pipeline, citation checks | [0001](decisions/0001-own-rag-pipeline.md), [0005](decisions/0005-fastapi-and-react.md) |
| PostgreSQL + pgvector | Documents, chunks, vectors, conversations, traces | [0002](decisions/0002-postgresql-pgvector.md) |
| Ollama | Runs the LLM and the embedding model | [0004](decisions/0004-ollama.md) |
| Reranking model | Puts the passages into a better order. The backend starts it in the `llama-server` of Ollama | [0010](decisions/0010-rerank-the-passages.md) |
| Indexing command | Reads PDFs and fills the database | [0003](decisions/0003-pdfplumber.md) |
| Evaluation command | Runs test questions and computes metrics | [0006](decisions/0006-own-metrics.md) |

PostgreSQL runs in Docker. The backend, the frontend and Ollama run directly on the computer, so
Docker needs no GPU access.

## Indexing

Runs when the documents change.

```mermaid
flowchart LR
    A[PDF files] --> B[Extract text and word positions]
    M[Metadata records] --> E
    B --> H[Hold back text that speaks to an AI assistant]
    H --> C[Split into chunks]
    H --> W[Review by a person]
    W --> H
    C --> D[Create embeddings]
    D --> E[(PostgreSQL)]
```

- The local model checks every new text first. What looks like an instruction for an AI assistant stays
  out of the index until a person releases it, see [0007](decisions/0007-hold-back-hidden-instructions.md).
- One numbered section of a document becomes one chunk. The 295 sections have 77 words on average and
  at most 231, so none of them has to be split.
- Headings are recognised by the font sizes of our own PDFs. Documents from another source would need
  other rules.
- Table rows carry their column names, for example `Office: Lisbon | Vacation days per calendar year: 25`.
- The embedding model reads the document title and the section name together with the text.
- The record at the start of a document is not a chunk. Its content is in the table `documents`.
- Every chunk keeps its document, pages and the position of its words, for highlighting.
- The command replaces the whole index in one transaction. Running it again creates no duplicates,
  and after a failure the old index is still there.
- The command reads only `data/pdfs`. It never reads `eval/` or `tr_docs/`. A PDF without a metadata
  record, or a record without an access level, stops it.

## Answering a question

```mermaid
flowchart TD
    Q[Question] --> S[Read role from the server session]
    S --> F[Complete a follow-up question from the conversation]
    F --> V[Create question embedding]
    V --> R[Search with role filter in SQL: 30 chunks]
    R --> O[Order them with the reranking model]
    O --> P[Build prompt from the best 10]
    P --> L[Local LLM]
    L --> K[Check citations in code]
    K --> U[Answer with links to PDF pages]
```

1. The backend reads the role from the session and turns it into a list of allowed access levels.
2. From the second question on, the local model completes a question like "And in Lisbon?" from the conversation,
   see [0009](decisions/0009-complete-follow-up-questions.md). It sees only turns that the role may read.
3. The search returns the 30 closest chunks, only from documents with an allowed access level.
4. The reranking model reads the question together with each of them, and the best 10 go on. Without this model, the
   order of the search stays.
5. The prompt contains the question and numbered passages. Each passage carries its title, version,
   status and effective dates, so the model can tell current rules from old ones.
6. The model answers and marks its sources as `[1]`, `[2]`.
7. The backend checks every marker against the passages it sent. A marker that matches no passage is
   never shown as a source. An answer without any valid marker is shown with a warning that its source
   could not be verified.
8. The interface links each valid marker to the PDF page and highlights the passage. It never shows images or
   links from an answer, and the browser may load images and data only from the app itself.

All three models fit into the video memory together, about 4.8 GB. They free it after five minutes without a question.
The page asks the backend to load them when it opens, because loading takes some seconds.

## Access control

The SQL query is the boundary. Restricted text never leaves the database for a role that may not
see it. The second condition leaves out old documents, unless the question names their time.

```sql
SELECT c.id, c.content, c.embedding <=> :question AS distance
FROM chunks c
JOIN documents d ON d.id = c.document_id
WHERE d.access = ANY(:allowed_access)
  AND (d.status = 'active' OR (d.effective_from <= :end AND d.effective_to >= :start))
ORDER BY distance
LIMIT :top_k;
```

| Role | Allowed access levels |
|---|---|
| Employee | `all` |
| HR | `all`, `hr` |
| Software Engineer | `all`, `engineering` |

- The access level is stored once, on the document. Changing it takes effect on the next query.
- The browser never sends access levels. It picks a demo role, and the server does the mapping.
- A request for a restricted document returns "not found", the same as for a document that does not
  exist.
- Changing the role starts a new conversation. Conversations and traces belong to the role that
  created them.
- Every request checks the access level again. If a document becomes restricted later, stored answers that
  used it are no longer shown.
- There is no login. Anyone using the app can pick any role, which is acceptable because the app is
  local and the data is fictional.

## Data model

| Table | Main fields |
|---|---|
| `documents` | id, title, file name, author, department, version, status, dates, locations, access |
| `document_relations` | document, related document, kind (`supersedes` or `related`) |
| `chunks` | id, document id, position, start page, end page, section, text, word boxes, embedding |
| `paragraph_checks` | fingerprint of a checked text, suspicious or not |
| `index_runs` | id, time, kind of chunks, embedding model, number of documents and chunks |
| `conversations` | id, role, created time |
| `messages` | id, conversation id, sender, text, citations, outcome, whether the answer was cut off |
| `traces` | id, message id, completed question, access filter, time filter, retrieved chunks with scores and their place in the search, models, token counts, timings |

A trace stores the numbers and scores of the retrieved chunks, not their text.

All embeddings in the database come from one model. Changing the embedding model means indexing
again, because vectors from different models cannot be compared. The search reads the name of the
model from `index_runs`, so a question is always embedded with the model of the index.

## API

The session is a cookie that scripts in the browser cannot read. The backend answers only requests for `localhost` and
`127.0.0.1`. The chat sends one JSON object per line: pieces of the text first, then the checked answer.

| Method and path | Purpose |
|---|---|
| `GET /api/session` | The current role and its conversation |
| `POST /api/session` | Choose a demo role and start a new conversation |
| `POST /api/models/load` | Load the models before the first question |
| `GET /api/examples` | Example questions for the role |
| `GET /api/examples/{id}/expected` | The expected answer of an example question |
| `POST /api/chat` | Ask a question; the answer is streamed |
| `GET /api/documents` | List the documents visible to the role |
| `GET /api/documents/{id}` | Document details |
| `GET /api/documents/{id}/file` | The PDF itself |
| `GET /api/documents/{id}/passages/{position}` | Pages and areas of a passage, for highlighting |
| `GET /api/traces/{message_id}` | Data for the Retrieval Inspector |
| `GET /api/health` | Whether the database and the models are available |

## Behaviour in special cases

| Case | Behaviour |
|---|---|
| Nothing relevant found | The system says the available documents do not contain the answer |
| Old and current version of a document | The old one is searched only if the question names a time in which it was valid, see [0008](decisions/0008-old-documents-only-for-their-time.md) |
| Two valid documents disagree | The prompt tells the model to give both values with their sources. The small model does not do this reliably: of the two test questions about it, one answer names only one value, and the other gives a false reason for the difference (Q03 and Q79 in `eval/answers/results/`) |
| Instructions hidden in a PDF | The model has no tools and cannot change anything or open other documents. It could repeat such an instruction to the reader, so suspicious paragraphs are held back before indexing. The check can be deceived, see [0007](decisions/0007-hold-back-hidden-instructions.md) |
| Ollama is not running | Chat is disabled with a clear message; documents stay available |
| The reranking model is missing or fails | Answers continue in the order of the search, and the Inspector says so |

## Testing

| Level | Needs a model? | Runs in CI? |
|---|---|---|
| Unit tests for chunking, citation checks and metrics | No | Yes |
| Database tests, including one permission test per role and endpoint | No, uses fixed vectors | Yes |
| Retrieval and answer evaluation | Yes | No, runs locally |
| Connections of the backend, Ollama and the reranking model while they answer: only inside the computer | Yes | No, checked by hand on 2026-12-24 |

## Repository layout

```text
backend/    FastAPI app, RAG pipeline, indexing and evaluation commands
frontend/   React app
data/       facts, document sources, generated PDFs, metadata
eval/       test questions, security test documents and results, never indexed
docs/       documentation and decision records
tr_docs/    Turkish copies of the documentation, local only, ignored by git
```
