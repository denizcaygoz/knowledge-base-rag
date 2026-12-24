# 0005: Build the application with FastAPI and React

Status: accepted, 2026-12-20

## Context

The interface must stream answers, open a PDF at the cited page and highlight the passage. The demo
video will mostly show this interface.

## Decision

- Backend: Python with FastAPI
- Frontend: React with TypeScript, built with Vite, styled with Tailwind CSS
- PDF display: react-pdf

## Alternatives

| Option | For | Against |
|---|---|---|
| Streamlit | Very fast to build, Python only | We found no way to open a page or highlight text in its [PDF viewer](https://docs.streamlit.io/develop/api-reference/media/st.pdf) |
| Next.js | Server rendering, good for public sites | A local app gains nothing from server rendering |

## Consequences

- Two languages and two sets of tools to maintain.
- The backend streams an answer as one JSON object per line. The browser reads it with `fetch`.
- [react-pdf](https://github.com/wojtekmaj/react-pdf) is MIT licensed, needs React 19 and has a text
  layer, which highlighting builds on.
- [Vite needs Node.js 20.19+ or 22.12+](https://vite.dev/guide/). Ubuntu 24.04 ships an
  older version.

Sources checked on 2026-12-20.
