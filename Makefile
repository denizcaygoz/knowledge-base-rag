# Use DOCKER="sudo docker" if your account may not talk to Docker directly.
DOCKER ?= docker
SHELL := bash

# Use the Node.js version from .nvmrc when nvm is installed, otherwise the one on the PATH.
NODE = if [ -s "$$HOME/.nvm/nvm.sh" ]; then . "$$HOME/.nvm/nvm.sh" --no-use; nvm use --silent; fi

# For `make search Q="..." ROLE=hr` and `make ask Q="..." ROLE=hr`. The roles are employee, hr and engineer.
ROLE ?= employee
Q ?= How many vacation days do I get?

.PHONY: setup db schema pdfs index review search ask measure-search measure-answers measure-follow-ups backend frontend lint test

setup:
	cd backend && uv sync
	$(NODE) && cd frontend && npm ci

db:
	$(DOCKER) compose up -d --wait

schema:
	cd backend && uv run python -m app.db

pdfs:
	cd backend && uv run python -m tools.build_pdfs && uv run python -m tools.build_pdfs --security

index:
	cd backend && uv run python -m app.index

review:
	cd backend && uv run python -m app.review

search:
	cd backend && uv run python -m app.search "$(Q)" --role $(ROLE)

ask:
	cd backend && uv run python -m app.ask "$(Q)" --role $(ROLE)

measure-search:
	cd backend && uv run python -m tools.measure_search qwen3-embedding:0.6b --device gpu

measure-answers:
	cd backend && uv run python -m tools.measure_answers --top-k 5 10
	cd backend && uv run python -m tools.measure_answers --security --top-k 5 10

measure-follow-ups:
	cd backend && uv run python -m tools.measure_follow_ups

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
