# ARCHITECTURE.md

## MCP Vault Architecture

MCP Vault is built with a modular, layered architecture designed for extensibility and maintainability.

### High-Level Architecture

```
┌────────────────────────────────┐
│  Claude / MCP Clients          │
│  (Claude Desktop, etc)         │
└──────────────────┬─────────────┘
                   │
              MCP Transport
        (stdio / sse / streamable-http)
                   │
        ┌──────────▼──────────┐
        │  FastMCP Server     │
        │  (tool handlers)    │
        └──────────┬──────────┘
                   │
        ┌──────────▼──────────────────┐
        │  config.load_runtime_      │
        │  settings + create_backend   │
        └──────────┬──────────────────┘
                   │
    ┌──────────────▼──────────────────┐
    │  Abstract Backend Interface     │
    │  (BaseNoteBackend)              │
    └──────────┬────────────────────┬─┘
               │                    │
      ┌────────▼──────────┐  ┌──────▼──────────────┐
      │ InMemoryBackend   │  │ ObsidianBackend     │
      │ - Dict storage    │  │ - ``mcp-notes/``    │
      │ - Ephemeral       │  │ - YAML frontmatter │
      └───────────────────┘  └─────────────────────┘
```

There is no separate “service” layer today: MCP tools call the active `BaseNoteBackend` instance directly. A dedicated service object could be introduced later if orchestration grows (caching, auth, quotas).

### Component Overview

#### **1. MCP Server Layer** (`src/mcp_notes/server.py`)

The FastMCP server exposes MCP tools that clients can call:

- `create_note()` - Create new note
- `read_note()` - Retrieve note by ID
- `update_note()` - Update content/tags
- `delete_note()` - Remove note
- `search_notes()` - Full-text search
- `list_notes()` - List all notes
- `add_tags()` - Add tags to note
- `get_tags()` - Get all unique tags

Each tool validates inputs (via Pydantic where applicable), delegates to the backend, and formats JSON-serializable responses.

#### **2. Configuration** (`src/mcp_notes/config.py`)

- Loads optional `.env` via `python-dotenv` (`apply_dotenv`): cwd walk first, then repo-root `.env` beside `pyproject.toml` so MCP hosts with a foreign cwd still load `mcp-notes/.env`
- Parses `LOG_LEVEL`, optional explicit `NOTES_BACKEND`, `MCP_TRANSPORT`, and `OBSIDIAN_VAULT_PATH`
- When `NOTES_BACKEND` is **unset** and `OBSIDIAN_VAULT_PATH` resolves to an **existing directory**, the effective backend is **Obsidian**; otherwise **in-memory**. Explicit `NOTES_BACKEND=in_memory` or `obsidian` always wins.
- `create_backend()` returns `InMemoryBackend` or `ObsidianBackend` accordingly

#### **3. Backend Interface** (`src/mcp_notes/backend.py`)

**Abstract Base Class**: `BaseNoteBackend`

Defines the contract that all backends must implement (create, read, update, delete, search, list, tag helpers).

**Concrete implementations**

- **`InMemoryBackend`**: dict-backed storage for development and tests; data is lost on process exit.
- **`ObsidianBackend`** (`src/mcp_notes/obsidian_backend.py`): persists each note as `<vault>/mcp-notes/<slug>-<timestamp>.md` with YAML frontmatter (title, tags, timestamps, `note_id`) and a Markdown body. Note IDs are UUIDs (stored in YAML frontmatter); filenames use a human-readable slug + unix timestamp (e.g. `amd-earnings-1747079291.md`). Path containment is verified via `Path.is_relative_to`.

Shared **`calculate_relevance()`** implements the same scoring rules for in-memory and vault search.

#### **4. Data Models** (`src/mcp_notes/models.py`)

**Core Models** (Pydantic):

- `Note` - Complete note with ID, title, content, tags, metadata
- `NoteCreateRequest` - Input for creating notes
- `NoteUpdateRequest` - Input for updating notes
- `NoteMetadata` - Timestamps, word count, custom fields
- `SearchResult` - Search result with relevance score
- `SearchResponse` / `NoteListResponse` / `TagsResponse` - structured API shapes (optional for future typing of tool outputs)

#### **5. Error Handling** (`src/mcp_notes/errors.py`)

Custom exception hierarchy:

```
MCP_NotesError (base)
├── NoteNotFoundError
├── NoteAlreadyExistsError
├── InvalidNoteDataError
├── SearchError
└── BackendError
```

Tools catch `MCP_NotesError` and return `{ "success": false, "error": "..." }` to the client.

#### **6. Testing** (`tests/`)

- **`test_backend.py`**: `InMemoryBackend` CRUD, search, list, tags (including multi-tag AND filter on search)
- **`test_obsidian_backend.py`**: filesystem round-trips and tag/search behavior on a temporary vault
- **`test_config.py`**: environment parsing and backend factory errors
- **`test_server.py`**: tool handlers with an isolated backend plus `main()` exit paths (mocked `mcp.run`)
- **Coverage**: enforced at **≥80%** via pytest `--cov-fail-under=80` (see `pyproject.toml` / `Makefile` / CI)

### Data Flow Example

**User Request**: "Create a note about Q2 planning tagged 'work'"

```
1. Claude Client
   → call: create_note(title="Q2 Planning", content="...", tags=["work"])

2. MCP Server (server.py:create_note)
   → Build NoteCreateRequest (Pydantic)
   → await backend.create_note(request)

3. Backend (InMemoryBackend or ObsidianBackend)
   → Generate UUID for note ID
   → Normalize tags (lowercase, deduplicate)
   → Persist (dict insert or Markdown file write)
   → Return Note object

4. MCP Server Response
   → Return success=True with note_id, created_at, tags

5. Claude Client
   → Display: "Note created: Q2 Planning (ID: …)"
```

### Search Flow

**User Request**: "Search for notes about 'roadmap' that are tagged both 'work' and 'urgent'"

```
1. Client → search_notes(query="roadmap", tags=["work", "urgent"])

2. Backend.search_notes():
   → Iterate notes (in-memory dict values or vault ``*.md`` files)
   → Keep only notes whose tag set is a superset of the filter (every filter tag present)
   → Score remaining notes with calculate_relevance()
   → Sort by relevance descending
   → Truncate content snippets to 200 chars
   → Apply limit (clamped 1..500 in the server tool)
   → Return (SearchResult[], total)

3. Response to Client
   → Ranked results with scores
```

### Modularity and Extensibility

The abstract backend interface enables:

1. **Backend selection** via `OBSIDIAN_VAULT_PATH` (defaults to Obsidian when unset and the path is a directory) or an explicit `NOTES_BACKEND`, without changing MCP tool signatures.

2. **Custom backends**: implement `BaseNoteBackend` for databases, object storage, or hosted APIs.

3. **Future middleware**: decorators or wrappers for caching, rate limiting, audit logging, or encryption.

### Performance Characteristics

**InMemoryBackend**

- Create / read / update / delete: O(1) expected
- Search / list: O(n) over notes

**ObsidianBackend**

- Create / read / update / delete: O(1) per note (single file)
- Search / list / get_tags: O(n) over files under `mcp-notes/`

### Security Considerations

1. **Input validation** via Pydantic on create/update payloads.
2. **Obsidian note paths** restricted to `<slug>-<ts>.md` files inside `<vault>/mcp-notes/`.
3. **No dynamic code execution** in note handling.
4. **Symlinks**: resolved paths must remain under the configured notes directory before writes.

### Future Enhancements (Roadmap)

- **v1.x**: Wikilinks, attachments, richer search (regex, date ranges), templates
- **v1.1.0**: First-class HTTP hosting, authentication, rate limiting
- **v2.0.0**: Plugin system, knowledge graph, external full-text index
- **v2.1.0**: Multi-vault support, webhooks
