# MCP Vault

An MCP server that gives Claude persistent memory through your Obsidian vault — create, search, and manage notes directly from any AI chat. Built with **FastMCP** from the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk).

[![CI](https://github.com/LuisJLopez/mcp-vault/actions/workflows/ci.yml/badge.svg)](https://github.com/LuisJLopez/mcp-vault/actions)
[![Code Coverage](https://codecov.io/gh/LuisJLopez/mcp-vault/branch/main/graph/badge.svg)](https://codecov.io/gh/LuisJLopez/mcp-vault)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

MCP Vault enables Claude and other AI clients to create, read, update, search, and manage notes through a standardized MCP interface. Point **`OBSIDIAN_VAULT_PATH`** at your vault (via **`.env`**) to persist notes under **`mcp-notes/`** as Markdown; use **`NOTES_BACKEND=in_memory`** only when you want ephemeral storage.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/claude-mcp-demo.png" alt="Claude researching AMD earnings and saving to notes" /><br/>
      <sub><b>Claude researching AMD earnings and saving to notes</b></sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/obsidian-note-preview.png" alt="Saved note open inside Obsidian" /><br/>
      <sub><b>Saved note open inside Obsidian</b></sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/obsidian-file-list.png" alt="Human-readable filenames in the Obsidian sidebar" /><br/>
      <sub><b>Human-readable filenames in the Obsidian sidebar</b></sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/obsidian-new-preview.png" alt="Notes folder visible in Obsidian vault" /><br/>
      <sub><b>Notes folder visible in Obsidian vault</b></sub>
    </td>
  </tr>
</table>

### Key Features

✨ **Full CRUD Operations**
- Create, read, update, and delete notes
- Automatic metadata tracking (created_at, updated_at)

🔍 **Powerful Search**
- Full-text search across note content, titles, and tags
- Optional tag filter: notes must match **every** listed tag (AND semantics)
- Custom metadata in RAM; vault notes use YAML frontmatter under ``mcp-notes/``
- Date-range and regex search are not implemented yet; see [Future work](#future-work).

🏷️ **Tag Management**
- Add tags to notes; replace the full tag set via `update_note`
- Discover all tags in your vault

📦 **Production Ready**
- Type-safe (mypy strict mode)
- Comprehensive test coverage (≥80%)
- Automated CI/CD with GitHub Actions
- Pre-commit hooks for code quality

🔌 **Modular Architecture**
- Abstract backend interface
- In-memory implementation (optional; set ``NOTES_BACKEND=in_memory``)
- Obsidian vault storage: Markdown + YAML under ``<vault>/mcp-notes/`` when ``OBSIDIAN_VAULT_PATH`` is set (see [Environment Variables](#environment-variables))
- Easy to extend with custom backends

## Quick Start

### Prerequisites

- Python 3.10+ (3.12 recommended)
- UV package manager ([install](https://docs.astral.sh/uv/getting-started/))

### Installation

```bash
# Clone the repository
git clone https://github.com/LuisJLopez/mcp-vault.git
cd mcp-vault

# Install dependencies
make install

# (Optional) Install pre-commit hooks for development
make pre-commit-install
```

### Running the Server

```bash
# Start the server
make dev

# Or directly:
uv run mcp-vault
```

The server reads ``.env`` via ``python-dotenv``: first from the process working directory (and parents), then from **this repo’s root** (the directory that contains ``pyproject.toml``) if that file exists. That way MCP clients that start the process with an unrelated cwd still pick up ``mcp-vault/.env``. It starts with **stdio** transport by default unless ``MCP_TRANSPORT`` is set (see [Environment Variables](#environment-variables)).

### Using with Claude Desktop (the Claude app)

These steps are for the **Claude desktop application** (Anthropic’s macOS/Windows app), not the terminal `claude` CLI.

1. **Install the project once** (Terminal):

   ```bash
   cd /path/to/mcp-vault
   uv sync
   ```

2. **Quit Claude completely** (macOS: **Cmd+Q**). A window close is not enough.

3. **Edit the MCP config file**

   - In Claude: **Settings → Developer → Edit config**, **or**
   - On **macOS** open: **`~/Library/Application Support/Claude/claude_desktop_config.json`**
     (On Windows: `%APPDATA%\Claude\claude_desktop_config.json`; on Linux: `~/.config/Claude/claude_desktop_config.json`.)

4. **Merge** a `mcpServers` entry so Claude starts your **local** checkout (replace the path with your real `mcp-vault` folder):

   ```json
   {
     "mcpServers": {
       "mcp-vault": {
         "command": "uv",
         "args": ["--directory", "/Users/you/Software/mcp-vault", "run", "mcp-vault"]
       }
     }
   }
   ```

   If the file already has `"mcpServers"`, add only the `"mcp-vault": { ... }` block inside it. Keep the file valid JSON (commas between keys).

5. **Save**, then **launch Claude** again.

6. **Start a new chat** and confirm MCP tools appear (e.g. hammer / tools menu). Ask something like: *“Using mcp-vault, create a note titled …”*.

7. **Store notes in your Obsidian vault (recommended):** in `mcp-vault`, copy `.env.example` to **`.env`** (gitignored) and set **`OBSIDIAN_VAULT_PATH`** to the **absolute path** of your vault root (the folder that contains `.obsidian`). You can **omit** `NOTES_BACKEND`: if the path exists and is a directory, the server uses the **Obsidian** backend and writes Markdown under **`<vault>/mcp-notes/`**. Set **`NOTES_BACKEND=in_memory`** only if you want RAM-only notes for testing.

### Using with Claude Code (CLI / project MCP)

If you use **Claude Code** (the `claude` CLI / project workflow), add a **stdio** server from the repo root:

```bash
cd /path/to/mcp-vault
claude mcp add --transport stdio --scope project mcp-vault -- uv run mcp-vault
```

Then run **`claude mcp list`**, start Claude Code from **`mcp-vault`**, and **approve** the project MCP server if prompted. Alternatively, commit a **`.mcp.json`** at the project root with the same `command` / `args` as in [Claude Code MCP docs](https://code.claude.com/docs/en/mcp).

### Older: PyPI-only install (no local clone)

If you install **`mcp-vault` from PyPI** instead of a git checkout, you can point Claude Desktop at the published package:

```json
{
  "mcpServers": {
    "notes": {
      "command": "uv",
      "args": ["run", "--with", "mcp-vault", "mcp-vault"]
    }
  }
}
```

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
   │   MCP tools → BaseNoteBackend     │
   │   (create, read, search, tags)    │
   └──────────┬──────────────────┬─────┘
              │                  │
       ┌──────▼────┐      ┌──────▼──────────┐
       │ In-Memory │      │ Obsidian        │
       │ Backend   │      │ (mcp-notes/)    │
       └───────────┘      └─────────────────┘
```

### Directory Structure

```
mcp-vault/
├── src/mcp_notes/
│   ├── __init__.py              # Package entry point
│   ├── server.py                # FastMCP server & tools
│   ├── config.py                # Env / .env loading and backend factory
│   ├── backend.py               # Abstract backend + in-memory impl
│   ├── obsidian_backend.py      # Vault filesystem backend
│   ├── models.py                # Pydantic data models
│   └── errors.py                # Custom exceptions
├── tests/
│   ├── test_backend.py          # Backend unit tests
│   ├── test_obsidian_backend.py # Obsidian backend tests
│   ├── test_config.py           # Configuration unit tests
│   └── test_server.py           # MCP tool + CLI smoke tests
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

All tools are async and fully typed. Each returns `{ "success": true, ... }` on success or `{ "success": false, "error": "..." }` on failure.

### create_note
Create a new note with optional tags. Notes are saved as `<slug>-<timestamp>.md` in `<vault>/mcp-notes/`.

```
Input:
  - title: str (required)
  - content: str (required)
  - tags: list[str] (optional, default: [])

Output:
  - note_id: str  (UUID, stable identifier)
  - title: str
  - created_at: ISO datetime
  - tags: list[str]
  - word_count: int
```

**Example:**
```
User: "Create a note titled 'Meeting Notes' with content 'Discussed Q2 roadmap' and tag 'work'"
→ create_note(title="Meeting Notes", content="Discussed Q2 roadmap", tags=["work"])
→ Returns: { note_id: "a1b2c3d4-e5f6-...", created_at: "2026-05-12T10:30:00", ... }
```

### read_note
Retrieve a note by ID.

```
Input:
  - note_id: str (required, UUID)

Output:
  - note_id, title, content, tags, created_at, updated_at, word_count, char_count
```

### update_note
Modify note content and/or replace tags.

```
Input:
  - note_id: str (required)
  - content: str (optional — replaces existing content)
  - tags: list[str] (optional — replaces existing tag set)

Output:
  - note_id: str
  - updated_at: ISO datetime
  - changes: { content: bool, tags: bool, new_tags: list[str] | null }
```

### rename_note
Rename a note — updates the title in frontmatter and renames the file on disk.

```
Input:
  - note_id: str (required)
  - new_title: str (required)

Output:
  - note_id: str
  - old_title: str
  - new_title: str
  - updated_at: ISO datetime
```

### delete_note
Remove a note permanently.

```
Input:
  - note_id: str (required)

Output:
  - success: bool
  - note_id: str
  - deleted_at: ISO datetime
```

### search_notes
Full-text search across titles, content, and tags. When `tags` is provided, each result must contain **all** listed tags (AND semantics).

```
Input:
  - query: str (required)
  - tags: list[str] (optional, AND filter)
  - limit: int (optional, default: 50, max: 500)

Output:
  - results: list[{ note_id, title, content (truncated), tags, relevance_score }]
  - total: int
  - query_time_ms: int
```

**Example:**
```
User: "Search for notes about 'roadmap' tagged with 'work'"
→ search_notes(query="roadmap", tags=["work"])
→ Returns: { results: [...], total: 3, query_time_ms: 2 }
```

### list_notes
List all notes with full metadata.

```
Input:
  - limit: int (optional, default: 100, max: 1000)

Output:
  - notes: list[{ note_id, title, content, tags, created_at, updated_at, word_count, char_count }]
  - total: int
  - limit: int
```

### add_tags
Add tags to an existing note (merges with existing tags).

```
Input:
  - note_id: str (required)
  - tags: list[str] (required)

Output:
  - note_id: str
  - tags: list[str]  (full updated tag set)
```

### get_tags
List all unique tags across all notes in the vault.

```
Output:
  - tags: list[str]  (sorted)
  - count: int
```

### server_info
Diagnostic tool — confirms which backend is active and where notes are being written.

```
Output (Obsidian backend):
  - backend: "obsidian"
  - vault_path: str
  - notes_dir: str
  - persistent: true

Output (in-memory backend):
  - backend: "in_memory"
  - persistent: false
  - warning: str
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

Create a **`.env`** file in the project root (see [`.env.example`](.env.example); `.env` is gitignored).

**Storage (Obsidian vs RAM)**

- If **`OBSIDIAN_VAULT_PATH`** is set to an **existing directory** (your vault root) and you **do not** set `NOTES_BACKEND`, the server uses the **Obsidian** backend and persists notes under **`<vault>/mcp-notes/`** as Markdown with YAML frontmatter. Open the same vault in Obsidian to see them.
- Set **`NOTES_BACKEND=in_memory`** to force the ephemeral dict backend (e.g. quick tests) even when a vault path is present.
- Set **`NOTES_BACKEND=obsidian`** explicitly if you want to be explicit; behavior matches auto-selection when the vault path is valid.

```env
# Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
LOG_LEVEL=INFO

# Your Obsidian vault root (folder that contains .obsidian). When set to a real
# directory and NOTES_BACKEND is omitted, notes are written to <vault>/mcp-notes/
OBSIDIAN_VAULT_PATH=/Users/you/Obsidian/MyVault

# Optional: force RAM-only backend
# NOTES_BACKEND=in_memory

# Optional: explicit vault mode (usually unnecessary if OBSIDIAN_VAULT_PATH is set)
# NOTES_BACKEND=obsidian

# MCP transport: stdio | sse | streamable-http
MCP_TRANSPORT=stdio

# Reserved for future HTTP hosting (not wired yet)
# MCP_PORT=8000
```

## Future work

There is no versioned public roadmap. The README describes what exists today. Larger ideas (wikilinks, attachments, richer search, HTTP deployment, multi-vault, and similar) may be explored over time. Use [GitHub Issues](https://github.com/LuisJLopez/mcp-vault/issues) to discuss priorities or propose features.

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Quick Contribution Setup

```bash
# Fork and clone
git clone https://github.com/LuisJLopez/mcp-vault.git
cd mcp-vault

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

### "mcp-vault: command not found"

Make sure UV installed the package:
```bash
uv run mcp-vault --help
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
uv pip install --upgrade mypy types-PyYAML
```

## License

This project is licensed under the MIT License—see [LICENSE](LICENSE) for details.

## Acknowledgments

- MCP server via **FastMCP** ([MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)); optional [FastAPI](https://fastapi.tiangolo.com/) for future HTTP use
- Model Context Protocol by [Anthropic](https://modelcontextprotocol.io/)
- YAML via [PyYAML](https://pyyaml.org/)
- Package management with [UV](https://docs.astral.sh/uv/)
- Code quality via [Ruff](https://docs.astral.sh/ruff/) and [Mypy](http://mypy-lang.org/)

## Contact

Questions or suggestions? Open an [issue](https://github.com/LuisJLopez/mcp-vault/issues) or start a [discussion](https://github.com/LuisJLopez/mcp-vault/discussions).

For **security vulnerabilities**, use [GitHub private security advisories](https://github.com/LuisJLopez/mcp-vault/security/advisories/new) (see [SECURITY.md](SECURITY.md)); please do not report undisclosed issues in public issues.

---

**Happy note-taking! 📝**
