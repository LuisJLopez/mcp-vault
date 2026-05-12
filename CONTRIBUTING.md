# Contributing to MCP Vault

Thank you for your interest in contributing to MCP Vault! This document provides guidelines and instructions for contributing.

## Development Setup

### Prerequisites

- Python 3.10+ (3.12 recommended)
- UV package manager

### Getting Started

1. **Clone the repository**
   ```bash
   git clone https://github.com/LuisJLopez/mcp-vault.git
   cd mcp-vault
   ```

2. **Install dependencies**
   ```bash
   make install
   ```

3. **Install pre-commit hooks**
   ```bash
   make pre-commit-install
   ```

## Development Workflow

### Running Tests

```bash
# Run all tests with coverage
make test

# Run specific test file
uv run pytest tests/test_backend.py -v

# Run with debugging
uv run pytest tests/ -vv --tb=short
```

### Code Quality

```bash
# Check linting
make lint

# Auto-format code
make format

# Type checking
make type-check

# Run all checks (recommended before committing)
make ci
```

### Development Server

```bash
# Start MCP Vault server in development mode
make dev
```

## Code Standards

### Style Guide

- **Formatter**: Ruff (120 character line length)
- **Linter**: Ruff
- **Type Checking**: Mypy (strict mode)
- **Python Version**: Target 3.10+ (3.12 tested)

### Writing Code

1. **Type Hints**: All functions and variables must have type hints
   ```python
   def create_note(title: str, content: str, tags: list[str]) -> Note:
       """Create a new note."""
       pass
   ```

2. **Docstrings**: Use Google-style docstrings
   ```python
   def search_notes(query: str, tags: list[str] | None = None) -> list[Note]:
       """Search notes by query and optional tags.

       Args:
           query: Search query string
           tags: Optional list of tags to filter by

       Returns:
           List of matching Note objects

       Raises:
           ValueError: If query is empty
       """
       pass
   ```

3. **Error Handling**: Use custom exceptions from `mcp_notes.errors`
   ```python
   from mcp_notes.errors import NoteNotFoundError

   if note_id not in self.notes:
       raise NoteNotFoundError(f"Note {note_id} not found")
   ```

## Testing

- Write tests for all new features
- Use pytest conventions (`test_*.py` files in `tests/`)
- Aim for ≥80% code coverage
- Use async tests with pytest-asyncio

Example test:
```python
import pytest
from mcp_notes.backend import InMemoryBackend
from mcp_notes.models import NoteCreateRequest

@pytest.mark.asyncio
async def test_create_note():
    backend = InMemoryBackend()
    note = await backend.create_note(NoteCreateRequest(title="Test", content="Content", tags=["tag1"]))
    assert note.title == "Test"
    assert "tag1" in note.tags
```

## Git Workflow

1. **Create a branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make changes** and commit frequently
   ```bash
   git add .
   git commit -m "feat: add new feature description"
   ```

3. **Use conventional commits**
   - `feat:` New feature
   - `fix:` Bug fix
   - `docs:` Documentation
   - `refactor:` Code refactoring
   - `test:` Test additions
   - `chore:` Maintenance

4. **Push and create PR**
   ```bash
   git push origin feature/your-feature-name
   ```

## Commit Message Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

Example:
```
feat(backend): add full-text search across notes

Implement Levenshtein distance-based fuzzy matching for note content,
titles, and tags. Improves relevance of search results.

Closes #42
```

## Pull Request Process

1. Update documentation if needed
2. Add tests for new functionality
3. Ensure all tests pass locally: `make ci`
4. Update CHANGELOG.md with your changes
5. Link related issues in the PR description

## Reporting security issues

Do **not** open a public issue for security vulnerabilities. Use **[GitHub private security advisories](https://github.com/LuisJLopez/mcp-vault/security/advisories/new)** instead. See [SECURITY.md](SECURITY.md) for the full policy.

## Reporting Issues

- Use GitHub Issues for bug reports and feature requests
- Include reproduction steps for bugs
- Provide context about your environment (Python version, OS, etc.)

## Questions?

Open a GitHub discussion or issue with the `question` label.

Thank you for contributing! 🎉
