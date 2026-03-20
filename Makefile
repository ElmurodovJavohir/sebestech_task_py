.DEFAULT_GOAL := help

IMAGE := payment-engine

help:
	@echo ""
	@echo "  make build    Build the Docker image"
	@echo "  make test     Run the full test suite in Docker"
	@echo "  make demo     Run all payment scenarios and print sample logs"
	@echo "  make dev      Run tests locally (requires Python 3.11)"
	@echo ""

build:
	docker build -t $(IMAGE) .

test: build
	docker run --rm $(IMAGE) pytest -v

demo: build
	docker run --rm $(IMAGE) python scripts/demo.py

dev:
	pip install -r requirements.txt
	pip install -e .
	pytest -v
