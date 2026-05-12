# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0-alpha] - 2026-05-12

### Added

- Initial alpha release of MCP Vault
- In-memory note backend with CRUD operations
- Obsidian vault filesystem backend — notes persisted as `<slug>-<timestamp>.md` with YAML frontmatter under `<vault>/mcp-notes/`
- Auto-backend selection: Obsidian when `OBSIDIAN_VAULT_PATH` is set; in-memory otherwise
- Full-text search across notes, titles, and tags (AND tag semantics)
- Tag management: add, replace, and list all tags across the vault
- `rename_note` tool — updates title in frontmatter and renames file on disk
- `server_info` diagnostic tool — confirms active backend and vault path
- FastMCP server with stdio transport; SSE and streamable-HTTP available via `MCP_TRANSPORT`
- CLI entry point (`mcp-vault` command)
- `.env` loading with fallback to repo root so MCP hosts with unrelated cwd still pick up config
- Comprehensive test suite with pytest (≥80% coverage enforced)
- Ruff linting and mypy strict type checking
- GitHub Actions CI/CD pipeline (Python 3.10, 3.11, 3.12)
- Pre-commit hooks for code quality
- Makefile with common development commands

### Future work

- HTTP/JSON transport with auth (FastAPI/uvicorn, optional dependency)
- Advanced search: date ranges, regex, full-text index
- Note templates
- PyPI package distribution
