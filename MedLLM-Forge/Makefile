.PHONY: setup dev cpu gpu train benchmark evaluate test lint up down
setup:
	python -m pip install -r requirements-dev.txt
dev:
	uvicorn backend.app.main:app --reload --host 127.0.0.1
cpu:
	docker compose --profile cpu up --build
gpu:
	docker compose --profile gpu up --build
train:
	docker compose --profile training up --build
benchmark:
	python -m scripts.run_benchmark
evaluate:
	python -m pytest tests/test_metrics.py
test:
	python -m pytest
lint:
	ruff check .
up:
	docker compose up --build
down:
	docker compose down
