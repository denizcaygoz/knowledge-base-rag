# Use DOCKER="sudo docker" if your account may not talk to Docker directly.
DOCKER ?= docker
SHELL := bash

# Use the Node.js version from .nvmrc when nvm is installed, otherwise the one on the PATH.
NODE = if [ -s "$$HOME/.nvm/nvm.sh" ]; then . "$$HOME/.nvm/nvm.sh" --no-use; nvm use --silent; fi

.PHONY: setup db schema pdfs backend frontend lint test

setup:
	cd backend && uv sync
	$(NODE) && cd frontend && npm ci

db:
	$(DOCKER) compose up -d --wait

schema:
	cd backend && uv run python -m app.db

pdfs:
	cd backend && uv run python -m tools.build_pdfs && uv run python -m tools.build_pdfs --security

backend:
	cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload

frontend:
	$(NODE) && cd frontend && npm run dev

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	$(NODE) && cd frontend && npm run lint

test:
	cd backend && uv run pytest
	$(NODE) && cd frontend && npm test
