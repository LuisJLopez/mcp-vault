"""FastMCP server implementation for MCP Vault."""

from __future__ import annotations

import logging
import sys
import time
from datetime import datetime
from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from .backend import BaseNoteBackend, InMemoryBackend
from .config import apply_dotenv, create_backend, load_runtime_settings
from .errors import MCP_NotesError
from .models import NoteCreateRequest
from .obsidian_backend import ObsidianBackend

logger = logging.getLogger(__name__)

# Default backend at import (tests may monkeypatch ``backend`` before tools run)
mcp = FastMCP("MCP Vault")
backend: BaseNoteBackend = InMemoryBackend()


# Tool: create_note
@mcp.tool()
async def create_note(title: str, content: str, tags: list[str] | None = None) -> dict[str, Any]:
    """Create a new note with optional tags.

    Args:
        title: The note title (required, non-empty).
        content: The note content (required, non-empty).
        tags: Optional list of tags to associate with the note.

    Returns:
        Dictionary containing note_id, created_at, and metadata.
    """
    try:
        request = NoteCreateRequest(title=title, content=content, tags=tags or [])
        note = await backend.create_note(request)

        return {
            "success": True,
            "note_id": note.note_id,
            "title": note.title,
            "created_at": note.metadata.created_at.isoformat(),
            "tags": note.tags,
            "word_count": note.metadata.word_count,
        }
    except (MCP_NotesError, ValidationError) as e:
        logger.error("Error creating note: %s", e)
        return {"success": False, "error": str(e)}


# Tool: read_note
@mcp.tool()
async def read_note(note_id: str) -> dict[str, Any]:
    """Retrieve a note by its ID.

    Args:
        note_id: The unique note identifier.

    Returns:
        Dictionary containing full note data including content, tags, and metadata.
    """
    try:
        note = await backend.read_note(note_id)

        return {
            "success": True,
            "note_id": note.note_id,
            "title": note.title,
            "content": note.content,
            "tags": note.tags,
            "created_at": note.metadata.created_at.isoformat(),
            "updated_at": note.metadata.updated_at.isoformat(),
            "word_count": note.metadata.word_count,
            "char_count": note.metadata.char_count,
        }
    except MCP_NotesError as e:
        logger.error("Error reading note %s: %s", note_id, e)
        return {"success": False, "error": str(e)}


# Tool: update_note
@mcp.tool()
async def update_note(note_id: str, content: str | None = None, tags: list[str] | None = None) -> dict[str, Any]:
    """Update a note's content and/or tags.

    Args:
        note_id: The unique note identifier.
        content: New content (optional).
        tags: New tags (optional, replaces existing tags).

    Returns:
        Dictionary containing updated_at timestamp and changes made.
    """
    try:
        note = await backend.update_note(note_id, content=content, tags=tags)

        return {
            "success": True,
            "note_id": note.note_id,
            "updated_at": note.metadata.updated_at.isoformat(),
            "changes": {
                "content": content is not None,
                "tags": tags is not None,
                "new_tags": note.tags if tags is not None else None,
            },
        }
    except MCP_NotesError as e:
        logger.error("Error updating note %s: %s", note_id, e)
        return {"success": False, "error": str(e)}


# Tool: rename_note
@mcp.tool()
async def rename_note(note_id: str, new_title: str) -> dict[str, Any]:
    """Rename a note by updating its title (and filename on disk when using Obsidian backend).

    Args:
        note_id: The unique note identifier.
        new_title: The new title for the note.

    Returns:
        Dictionary with updated note_id, old_title, new_title, and updated_at.
    """
    try:
        old = await backend.read_note(note_id)
        old_title = old.title
        note = await backend.rename_note(note_id, new_title)
        return {
            "success": True,
            "note_id": note.note_id,
            "old_title": old_title,
            "new_title": note.title,
            "updated_at": note.metadata.updated_at.isoformat(),
        }
    except MCP_NotesError as e:
        logger.error("Error renaming note %s: %s", note_id, e)
        return {"success": False, "error": str(e)}


# Tool: delete_note
@mcp.tool()
async def delete_note(note_id: str) -> dict[str, Any]:
    """Delete a note permanently.

    Args:
        note_id: The unique note identifier.

    Returns:
        Dictionary with success status and deletion timestamp.
    """
    try:
        success = await backend.delete_note(note_id)
        return {
            "success": success,
            "note_id": note_id,
            "deleted_at": datetime.now().isoformat(),
        }
    except MCP_NotesError as e:
        logger.error("Error deleting note %s: %s", note_id, e)
        return {"success": False, "error": str(e)}


# Tool: search_notes
@mcp.tool()
async def search_notes(query: str, tags: list[str] | None = None, limit: int = 50) -> dict[str, Any]:
    """Search notes by text query with optional tag filtering.

    Performs full-text search across note titles, content, and tags.
    Results are sorted by relevance score.

    Args:
        query: The search query string (required, non-empty).
        tags: Optional list of tags to filter by (notes must have every listed tag).
        limit: Maximum number of results (default: 50, max: 500).

    Returns:
        Dictionary containing results list, total_count, and query_time_ms.
    """
    try:
        limit = min(max(limit, 1), 500)  # Clamp between 1 and 500

        start_time = time.time()
        results, total_count = await backend.search_notes(query, tags=tags, limit=limit)
        query_time = int((time.time() - start_time) * 1000)

        return {
            "success": True,
            "query": query,
            "results": [
                {
                    "note_id": r.note_id,
                    "title": r.title,
                    "content": r.content,
                    "tags": r.tags,
                    "relevance_score": round(r.relevance_score, 3),
                }
                for r in results
            ],
            "total": total_count,
            "limit": limit,
            "query_time_ms": query_time,
        }
    except MCP_NotesError as e:
        logger.error("Error searching notes: %s", e)
        return {"success": False, "error": str(e)}


# Tool: list_notes
@mcp.tool()
async def list_notes(limit: int = 100) -> dict[str, Any]:
    """List all notes in the vault.

    Args:
        limit: Maximum number of notes to return (default: 100, max: 1000).

    Returns:
        Dictionary containing notes list with metadata and total count.
    """
    try:
        limit = min(max(limit, 1), 1000)  # Clamp between 1 and 1000
        notes, total = await backend.list_notes(limit=limit)

        return {
            "success": True,
            "notes": [
                {
                    "note_id": n.note_id,
                    "title": n.title,
                    "tags": n.tags,
                    "created_at": n.metadata.created_at.isoformat(),
                    "updated_at": n.metadata.updated_at.isoformat(),
                    "word_count": n.metadata.word_count,
                }
                for n in notes
            ],
            "total": total,
            "limit": limit,
        }
    except MCP_NotesError as e:
        logger.error("Error listing notes: %s", e)
        return {"success": False, "error": str(e)}


# Tool: add_tags
@mcp.tool()
async def add_tags(note_id: str, tags: list[str]) -> dict[str, Any]:
    """Add tags to an existing note.

    Args:
        note_id: The unique note identifier.
        tags: List of tags to add (duplicates are removed).

    Returns:
        Dictionary containing updated tags list.
    """
    try:
        note = await backend.add_tags(note_id, tags)

        return {
            "success": True,
            "note_id": note.note_id,
            "tags": note.tags,
            "updated_at": note.metadata.updated_at.isoformat(),
        }
    except MCP_NotesError as e:
        logger.error("Error adding tags to %s: %s", note_id, e)
        return {"success": False, "error": str(e)}


# Tool: get_tags
@mcp.tool()
async def get_tags() -> dict[str, Any]:
    """Get all unique tags in the vault.

    Returns:
        Dictionary containing sorted list of all unique tags and count.
    """
    try:
        tags = await backend.get_tags()

        return {
            "success": True,
            "tags": tags,
            "count": len(tags),
        }
    except MCP_NotesError as e:
        logger.error("Error getting tags: %s", e)
        return {"success": False, "error": str(e)}


@mcp.tool()
async def server_info() -> dict[str, Any]:
    """Return diagnostic information about the running server.

    Use this to confirm which storage backend is active and where notes are
    being written. If backend is 'in_memory', notes are not persisted to disk.
    """
    if isinstance(backend, ObsidianBackend):
        return {
            "backend": "obsidian",
            "vault_path": str(backend._vault),
            "notes_dir": str(backend._notes_dir),
            "persistent": True,
        }
    return {
        "backend": "in_memory",
        "vault_path": None,
        "notes_dir": None,
        "persistent": False,
        "warning": "Notes are stored in RAM only and will be lost when the server restarts.",
    }


def main() -> None:
    """Entry point for the MCP Notes server.

    Can be invoked directly or via the mcp-vault CLI command.
    """
    global backend

    apply_dotenv()
    try:
        settings = load_runtime_settings()
    except ValueError as exc:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s", force=True)
        logging.getLogger(__name__).error("%s", exc)
        sys.exit(1)

    log_level_name = settings.log_level
    level = getattr(logging, log_level_name, logging.INFO)
    logging.basicConfig(level=level, format="%(levelname)s %(name)s %(message)s", force=True)

    try:
        backend = create_backend(settings)
    except ValueError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    from . import __version__

    logger.info(
        "Starting MCP Vault server (v%s) with %s transport and %s backend",
        __version__,
        settings.transport,
        settings.backend_kind,
    )

    try:
        mcp.run(transport=settings.transport)
    except KeyboardInterrupt:
        logger.info("MCP Vault server shut down")
        sys.exit(0)
    except Exception:
        logger.exception("Fatal error in MCP Vault server")
        sys.exit(1)


if __name__ == "__main__":
    main()
