# Makefile for GCS Media Browser

# Variables
PYTHON = python3
VENV_DIR = venv
PIP = $(VENV_DIR)/bin/pip
PYTEST = $(VENV_DIR)/bin/pytest
UVICORN = $(VENV_DIR)/bin/uvicorn
PYTHON_FILES = app/ tests/

.PHONY: all clean help setup install lint format test run docker-build docker-run

all: setup install test

help:
	@echo "Makefile for GCS Media Browser"
	@echo ""
	@echo "Usage:"
	@echo "  make setup          - Creates a Python virtual environment."
	@echo "  make install        - Installs dependencies from requirements.txt."
	@echo "  make lint           - Lints Python code using flake8 (requires flake8)."
	@echo "  make format         - Formats Python code using black (requires black)."
	@echo "  make test           - Runs pytest tests."
	@echo "  make run            - Runs the FastAPI application locally using Uvicorn."
	@echo "  make docker-build   - Builds the Docker image for the application."
	@echo "  make docker-run     - Runs the Docker container locally."
	@echo "  make clean          - Removes the virtual environment and __pycache__ directories."
	@echo ""

# Setup virtual environment
setup: $(VENV_DIR)/touchfile

$(VENV_DIR)/touchfile:
	@if [ ! -d "$(VENV_DIR)" ]; then \
		echo ">>> Creating virtual environment in $(VENV_DIR)..."; \
		$(PYTHON) -m venv $(VENV_DIR); \
	fi
	@touch $(VENV_DIR)/touchfile

# Install dependencies
install: $(VENV_DIR)/touchfile requirements.txt
	@echo ">>> Installing base dependencies from requirements.txt..."
	@$(PIP) install --upgrade pip
	@$(PIP) install -r requirements.txt
	@echo ">>> Base dependencies installed."

# Install development dependencies
install-dev: $(VENV_DIR)/touchfile requirements-dev.txt install
	@echo ">>> Installing development dependencies from requirements-dev.txt..."
	@$(PIP) install -r requirements-dev.txt
	@echo ">>> Development dependencies installed."

# Lint code (requires flake8)
lint: install-dev
	@echo ">>> Linting Python files..."
	@$(VENV_DIR)/bin/flake8 $(PYTHON_FILES) || true # Continue even if linting issues are found

# Format code (requires black)
format: install-dev
	@echo ">>> Formatting Python files..."
	@$(VENV_DIR)/bin/black $(PYTHON_FILES)

# Run tests
test: install-dev
	@echo ">>> Running tests..."
	@$(PYTEST) tests/

# Run the application locally
run: install
	@echo ">>> Starting FastAPI application with Uvicorn..."
	@$(UVICORN) app.api.main:app --reload --host 0.0.0.0 --port 8000

# Build Docker image
docker-build: Dockerfile
	@echo ">>> Building Docker image..."
	@docker build -t gcs-media-browser .
	@echo ">>> Docker image built: gcs-media-browser"

# Run Docker container
docker-run:
	@echo ">>> Running Docker container gcs-media-browser..."
	@docker run -p 8000:8000 -e GOOGLE_APPLICATION_CREDENTIALS=/app/gcp-credentials.json -v $(shell pwd)/gcp-credentials.json:/app/gcp-credentials.json:ro gcs-media-browser
	@echo ">>> Application accessible at http://localhost:8000"


# Clean up
clean:
	@echo ">>> Cleaning up..."
	@rm -rf $(VENV_DIR)
	@find . -type d -name "__pycache__" -exec rm -rf {} +
	@find . -type f -name "*.pyc" -delete
	@echo ">>> Clean up complete."
