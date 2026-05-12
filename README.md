# MCP Notes

A production-ready Model Context Protocol (MCP) server for intelligent note-taking, built with FastAPI and designed for seamless Obsidian integration.

[![CI](https://github.com/yourusername/mcp-notes/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/mcp-notes/actions)
[![Code Coverage](https://codecov.io/gh/yourusername/mcp-notes/branch/main/graph/badge.svg)](https://codecov.io/gh/yourusername/mcp-notes)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

MCP Notes enables Claude and other AI clients to create, read, update, search, and manage notes through a standardized MCP interface. The modular architecture allows you to start with in-memory storage today and switch to Obsidian vault integration tomorrow—without changing a single line of client code.

### Key Features

✨ **Full CRUD Operations**
- Create, read, update, and delete notes
- Automatic metadata tracking (created_at, updated_at)

🔍 **Powerful Search**
- Full-text search across note content, titles, and tags
- Filter by tags, date ranges, and custom metadata

🏷️ **Tag Management**
- Add, remove, and organize notes with tags
- Discover all tags in your vault

📦 **Production Ready**
- Type-safe (mypy strict mode)
- Comprehensive test coverage (≥80%)
- Automated CI/CD with GitHub Actions
- Pre-commit hooks for code quality

🔌 **Modular Architecture**
- Abstract backend interface
- In-memory implementation (v0.1.0)
- Obsidian filesystem adapter (roadmap)
- Easy to extend with custom backends

## Quick Start

### Prerequisites

- Python 3.10+ (3.12 recommended)
- UV package manager ([install](https://docs.astral.sh/uv/getting-started/))

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/mcp-notes.git
cd mcp-notes

# Install dependencies
make install

# (Optional) Install pre-commit hooks for development
make pre-commit-install
```

### Running the Server

```bash
# Start the MCP Notes server
make dev

# Or directly:
uv run mcp-notes
```

The server will start with stdio transport by default, ready for your MCP client to connect.

### Using with Claude Desktop

1. Locate your Claude config file: `~/.claude_desktop_config.json`
2. Add the following to the `mcpServers` section:

```json
{
  "mcpServers": {
    "notes": {
      "command": "uv",
      "args": ["run", "--with", "mcp-notes", "mcp-notes"]
    }
  }
}
```

3. Restart Claude Desktop
4. Try asking: *"Create a note about my project roadmap with tags 'project' and 'planning'"*

## Architecture

```
┌─────────────────┐
│  Claude/Client  │
│   (MCP Client)  │
└────────┬────────┘
         │
    MCP Transport (stdio/http)
         │
┌────────▼────────┐
│   FastMCP       │
│   Server        │
└────────┬────────┘
         │
   ┌─────▼────────────────────────────┐
   │   NoteService (abstract)          │
   │   - create_note()                 │
   │   - read_note()                   │
   │   - search_notes()                │
   │   - manage_tags()                 │
   └──────────┬──────────────────┬─────┘
              │                  │
       ┌──────▼────┐      ┌──────▼──────────┐
       │ In-Memory │      │ Obsidian        │
       │ Backend   │      │ Backend (v1.0.0)│
       │ (v0.1.0)  │      │ (filesystem)    │
       └───────────┘      └─────────────────┘
```

### Directory Structure

```
mcp-notes/
├── src/mcp_notes/
│   ├── __init__.py              # Package entry point
│   ├── server.py                # FastMCP server & tools
│   ├── backend.py               # Abstract backend + in-memory impl
│   ├── models.py                # Pydantic data models
│   └── errors.py                # Custom exceptions
├── tests/
│   ├── test_backend.py          # Backend unit tests
│   └── test_server.py           # MCP integration tests
├── docs/                        # Documentation
├── Makefile                     # Development commands
├── pyproject.toml               # Project metadata & dependencies
├── .pre-commit-config.yaml      # Git hooks
├── .github/workflows/ci.yml     # GitHub Actions
├── README.md                    # This file
├── CHANGELOG.md                 # Version history
└── CONTRIBUTING.md              # Contribution guidelines
```

## Available MCP Tools

All tools are async and fully typed.

### create_note
Create a new note with optional tags.

```
Input:
  - title: str (required)
  - content: str (required)
  - tags: list[str] (optional, default: [])

Output:
  - note_id: str
  - created_at: datetime
  - metadata: dict
```

**Example:**
```
User: "Create a note titled 'Meeting Notes' with content 'Discussed Q2 roadmap' and tag 'work'"
→ create_note(title="Meeting Notes", content="Discussed Q2 roadmap", tags=["work"])
→ Returns: { note_id: "abc123", created_at: "2026-05-12T10:30:00", metadata: {...} }
```

### read_note
Retrieve a note by ID.

```
Input:
  - note_id: str (required)

Output:
  - note_id: str
  - title: str
  - content: str
  - tags: list[str]
  - created_at: datetime
  - updated_at: datetime
```

### update_note
Modify note content and/or tags.

```
Input:
  - note_id: str (required)
  - content: str (optional)
  - tags: list[str] (optional)

Output:
  - note_id: str
  - updated_at: datetime
  - changes: dict
```

### delete_note
Remove a note.

```
Input:
  - note_id: str (required)

Output:
  - success: bool
  - deleted_at: datetime
```

### search_notes
Search notes by text query and optional tag filters.

```
Input:
  - query: str (required)
  - tags: list[str] (optional)
  - limit: int (optional, default: 50)

Output:
  - results: list[Note]
  - total_count: int
  - query_time_ms: int
```

**Example:**
```
User: "Search for notes about 'roadmap' tagged with 'work'"
→ search_notes(query="roadmap", tags=["work"])
→ Returns: { results: [...], total_count: 3, query_time_ms: 2 }
```

### list_notes
Get all notes with metadata.

```
Input:
  - limit: int (optional, default: 100)

Output:
  - notes: list[NoteMetadata]
  - total: int
```

### add_tags
Add tags to an existing note.

```
Input:
  - note_id: str (required)
  - tags: list[str] (required)

Output:
  - note_id: str
  - tags: list[str]
```

### get_tags
List all unique tags in the vault.

```
Output:
  - tags: list[str]
  - count: int
```

## Development

### Running Tests

```bash
# Run all tests with coverage report
make test

# Watch mode (requires pytest-watch, install separately)
uv run pytest-watch tests/

# Specific test file
uv run pytest tests/test_backend.py -v
```

### Code Quality

```bash
# Run all quality checks
make ci

# Individual checks:
make lint          # Ruff linting
make format        # Auto-format code
make type-check    # Mypy type checking

# Coverage report (opens in browser)
make test
```

### Environment Variables

Create a `.env` file to customize behavior:

```env
# Logging level (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO

# Backend type (in_memory, obsidian)
NOTES_BACKEND=in_memory

# For Obsidian backend (future)
OBSIDIAN_VAULT_PATH=/Users/you/Obsidian/MyVault

# MCP transport (stdio, http)
MCP_TRANSPORT=stdio

# HTTP server port (if MCP_TRANSPORT=http)
MCP_PORT=8000
```

## Roadmap

### v1.0.0 (Planned)
- [ ] Obsidian filesystem backend
- [ ] YAML frontmatter support
- [ ] Wikilink syntax preservation (`[[note]]`)
- [ ] Attachment/binary file support
- [ ] Advanced search (regex, date ranges)
- [ ] Note templates

### v1.1.0
- [ ] HTTP/JSON transport (scalable deployment)
- [ ] Authentication layer
- [ ] Rate limiting
- [ ] Webhook support for vault changes
- [ ] Batch operations (bulk create/update/delete)

### v2.0.0
- [ ] Plugin system for custom backends
- [ ] Multi-vault support
- [ ] Knowledge graph/relationship tracking
- [ ] Full-text indexing (Meilisearch integration)
- [ ] API documentation (OpenAPI/Swagger)

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Quick Contribution Setup

```bash
# Fork and clone
git clone https://github.com/yourusername/mcp-notes.git
cd mcp-notes

# Create a feature branch
git checkout -b feature/your-feature

# Install with dev dependencies and pre-commit hooks
make install
make pre-commit-install

# Make changes, run checks
make format
make ci

# Commit and push
git push origin feature/your-feature

# Open a PR on GitHub
```

## Troubleshooting

### "mcp-notes: command not found"

Make sure UV installed the package:
```bash
uv run mcp-notes --help
```

If this works, add the UV binary path to your PATH, or use `uv run` prefix for all commands.

### "ModuleNotFoundError: No module named 'mcp'"

Reinstall dependencies:
```bash
make clean
make install
```

### Type checking errors

Ensure you're using Python 3.10+:
```bash
python --version
```

Update mypy and type stubs:
```bash
uv pip install --upgrade mypy types-all
```

## License

This project is licensed under the MIT License—see [LICENSE](LICENSE) for details.

## Acknowledgments

- Built with [FastAPI](https://fastapi.tiangolo.com/)
- Model Context Protocol by [Anthropic](https://modelcontextprotocol.io/)
- Package management with [UV](https://docs.astral.sh/uv/)
- Code quality via [Ruff](https://docs.astral.sh/ruff/) and [Mypy](http://mypy-lang.org/)

## Contact

Questions or suggestions? Open an [issue](https://github.com/yourusername/mcp-notes/issues) or start a [discussion](https://github.com/yourusername/mcp-notes/discussions).

---

**Happy note-taking! 📝**
