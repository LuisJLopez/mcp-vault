.PHONY: help install dev test lint format type-check build clean pre-commit-install

# Default target
help:
	@echo "MCP Vault - Persistent Memory for Claude via Obsidian"
	@echo ""
	@echo "Available commands:"
	@echo ""
	@echo "  make help              Show this help message"
	@echo "  make install           Install dependencies with UV"
	@echo "  make dev               Install dev dependencies and run server"
	@echo "  make test              Run pytest with coverage report"
	@echo "  make lint              Run ruff linting check"
	@echo "  make format            Format code with ruff and fix issues"
	@echo "  make type-check        Run mypy type checking (strict mode)"
	@echo "  make build             Build distribution package"
	@echo "  make clean             Clean build artifacts and cache"
	@echo "  make pre-commit-install Install pre-commit hooks"
	@echo "  make ci                Run all CI checks (lint, type-check, test)"
	@echo ""

install:
	@echo "Installing dependencies with UV..."
	uv sync

dev: install
	@echo "Starting MCP Vault server in development mode..."
	uv run mcp-vault

test:
	@echo "Running tests with coverage..."
	uv run pytest --cov=src/mcp_notes --cov-report=term-missing --cov-report=html --cov-fail-under=80 tests/
	@echo ""
	@echo "Coverage report generated: htmlcov/index.html"

lint:
	@echo "Running ruff linting..."
	uv run ruff check src/ tests/

format:
	@echo "Formatting code with ruff..."
	uv run ruff check src/ tests/ --fix
	uv run ruff format src/ tests/
	@echo "Code formatted successfully!"

type-check:
	@echo "Running mypy type checking (strict mode)..."
	uv run mypy src/

build:
	@echo "Building distribution package..."
	uv build
	@echo "Build complete! Check dist/ directory"

clean:
	@echo "Cleaning build artifacts..."
	rm -rf build/ dist/ *.egg-info
	rm -rf .pytest_cache/ .mypy_cache/ .coverage htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	@echo "Clean complete!"

pre-commit-install:
	@echo "Installing pre-commit hooks..."
	uv run pre-commit install
	@echo "Pre-commit hooks installed!"

ci: lint type-check test
	@echo "✅ All CI checks passed!"

# Additional development targets
check-all: format lint type-check test
	@echo "✅ All checks passed and code formatted!"
