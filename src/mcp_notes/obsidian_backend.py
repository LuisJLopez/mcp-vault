"""Filesystem-backed notes under ``<vault>/mcp-notes/`` (YAML frontmatter + Markdown body)."""

from __future__ import annotations

import re
import time
import uuid
from datetime import datetime
from pathlib import Path

import yaml

from .backend import BaseNoteBackend, calculate_relevance
from .errors import InvalidNoteDataError, NoteNotFoundError
from .models import Note, NoteCreateRequest, NoteMetadata, SearchResult

# Matches the trailing unix timestamp appended to slug-based filenames.
_TS_SUFFIX_RE = re.compile(r"-(\d{9,11})$")

_SLUG_UNSAFE = re.compile(r"[^a-z0-9\s-]")
_SLUG_SPACES = re.compile(r"[\s_]+")
_SLUG_DASHES = re.compile(r"-{2,}")


def _title_slug(title: str, max_len: int = 60) -> str:
    """Convert a note title to a filesystem-safe slug (max ``max_len`` chars)."""
    s = title.lower()
    s = _SLUG_UNSAFE.sub("", s)
    s = _SLUG_SPACES.sub("-", s)
    s = _SLUG_DASHES.sub("-", s)
    s = s.strip("-")
    return s[:max_len].rstrip("-") or "note"


def _make_filename(title: str, ts: int) -> str:
    """Return ``<slug>-<ts>.md`` for ``title`` and unix timestamp ``ts``."""
    return f"{_title_slug(title)}-{ts}.md"


def _parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Split YAML frontmatter and Markdown body."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        raise InvalidNoteDataError("Missing frontmatter")
    yaml_lines: list[str] = []
    i = 1
    while i < len(lines) and lines[i].strip() != "---":
        yaml_lines.append(lines[i])
        i += 1
    if i >= len(lines):
        raise InvalidNoteDataError("Unterminated frontmatter")
    raw = "\n".join(yaml_lines)
    data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise InvalidNoteDataError("Invalid frontmatter")
    body = "\n".join(lines[i + 1 :]).rstrip("\n")
    return data, body


class ObsidianBackend(BaseNoteBackend):
    """Store each note as ``<vault>/mcp-notes/<slug>-<ts>.md`` with YAML frontmatter."""

    def __init__(self, vault_root: Path) -> None:
        self._vault = vault_root.resolve()
        self._notes_dir = (self._vault / "mcp-notes").resolve()
        self._notes_dir.mkdir(parents=True, exist_ok=True)

    def _assert_path_in_notes_dir(self, path: Path) -> Path:
        """Resolve ``path`` and verify it is contained within the notes directory.

        Uses ``Path.is_relative_to`` (Python 3.9+) rather than a string prefix
        check, which avoids false positives when a sibling directory name begins
        with the same characters as the notes directory.
        """
        resolved = path.resolve()
        if not resolved.is_relative_to(self._notes_dir):
            raise InvalidNoteDataError("Note path escapes vault notes directory")
        return resolved

    def _safe_read(self, path: Path) -> str:
        """Read ``path`` only if it is a regular file (not a symlink) inside the notes dir.

        Symlinks inside ``mcp-notes/`` could point outside the vault; we resolve
        and re-check containment after any link resolution to prevent data leakage.
        """
        resolved = path.resolve()
        if not resolved.is_relative_to(self._notes_dir):
            raise InvalidNoteDataError("Note path escapes vault notes directory")
        if not resolved.is_file():
            raise InvalidNoteDataError(f"Not a regular file: {path.name}")
        return resolved.read_text(encoding="utf-8")

    def _find_path_by_id(self, note_id: str) -> Path:
        """Scan ``mcp-notes/`` for the file whose frontmatter ``note_id`` matches."""
        sid = note_id.strip()
        for path in self._notes_dir.glob("*.md"):
            try:
                text = self._safe_read(path)
                data, _ = _parse_frontmatter(text)
                if str(data.get("note_id", "")) == sid:
                    return path.resolve()
            except (InvalidNoteDataError, OSError):
                continue
        raise NoteNotFoundError(note_id)

    def _load_note(self, path: Path, expected_id: str) -> Note:
        text = self._safe_read(path)
        data, body = _parse_frontmatter(text)
        created_raw = data.get("created_at")
        updated_raw = data.get("updated_at")
        if not isinstance(created_raw, str) or not isinstance(updated_raw, str):
            raise InvalidNoteDataError("Missing timestamps in frontmatter")
        created_at = datetime.fromisoformat(created_raw)
        updated_at = datetime.fromisoformat(updated_raw)
        title = data.get("title")
        if not isinstance(title, str):
            raise InvalidNoteDataError("Missing title in frontmatter")
        raw_tags = data.get("tags") or []
        if not isinstance(raw_tags, list):
            raise InvalidNoteDataError("Invalid tags in frontmatter")
        tags = sorted({str(t).strip().lower() for t in raw_tags if str(t).strip()})
        meta = NoteMetadata(
            created_at=created_at,
            updated_at=updated_at,
            word_count=len(body.split()) if body else 0,
            char_count=len(body),
        )
        nid = str(data.get("note_id", expected_id))
        return Note(
            note_id=nid,
            title=title,
            content=body,
            tags=tags,
            metadata=meta,
        )

    def _dump_note(self, note: Note) -> str:
        fm: dict[str, object] = {
            "note_id": note.note_id,
            "title": note.title,
            "tags": note.tags,
            "created_at": note.metadata.created_at.isoformat(),
            "updated_at": note.metadata.updated_at.isoformat(),
        }
        header = yaml.safe_dump(fm, sort_keys=True, allow_unicode=True).strip()
        body = note.content
        return f"---\n{header}\n---\n{body}\n"

    async def create_note(self, request: NoteCreateRequest) -> Note:
        if not request.title.strip():
            raise InvalidNoteDataError("Note title cannot be empty")
        if not request.content.strip():
            raise InvalidNoteDataError("Note content cannot be empty")

        note_id = str(uuid.uuid4())
        now = datetime.now()
        ts = int(time.time())
        tags = sorted({tag.strip().lower() for tag in request.tags if tag.strip()})
        content = request.content.strip()
        title = request.title.strip()
        note = Note(
            note_id=note_id,
            title=title,
            content=content,
            tags=tags,
            metadata=NoteMetadata(
                created_at=now,
                updated_at=now,
                word_count=len(content.split()),
                char_count=len(content),
            ),
        )
        path = self._assert_path_in_notes_dir(self._notes_dir / _make_filename(title, ts))
        path.write_text(self._dump_note(note), encoding="utf-8")
        return note

    async def read_note(self, note_id: str) -> Note:
        path = self._find_path_by_id(note_id)
        return self._load_note(path, note_id)

    async def update_note(self, note_id: str, content: str | None = None, tags: list[str] | None = None) -> Note:
        path = self._find_path_by_id(note_id)
        note = self._load_note(path, note_id)

        if content is not None:
            if not content.strip():
                raise InvalidNoteDataError("Content cannot be empty")
            note.content = content.strip()
            note.metadata.word_count = len(note.content.split())
            note.metadata.char_count = len(note.content)

        if tags is not None:
            note.tags = sorted({tag.strip().lower() for tag in tags if tag.strip()})

        note.metadata.updated_at = datetime.now()
        path.write_text(self._dump_note(note), encoding="utf-8")
        return note

    async def rename_note(self, note_id: str, new_title: str) -> Note:
        """Rename a note: update frontmatter title and rename the file on disk.

        The file is renamed to ``<new-slug>-<original-ts>.md``, preserving creation
        ordering. If the new filename collides with an existing file, the current
        unix timestamp is used instead so no data is overwritten.
        """
        new_title = new_title.strip()
        if not new_title:
            raise InvalidNoteDataError("New title cannot be empty")
        path = self._find_path_by_id(note_id)
        note = self._load_note(path, note_id)
        note.title = new_title
        note.metadata.updated_at = datetime.now()

        # Preserve original timestamp from filename when possible.
        m = _TS_SUFFIX_RE.search(path.stem)
        original_ts = int(m.group(1)) if m else int(path.stat().st_ctime)
        new_path = self._assert_path_in_notes_dir(self._notes_dir / _make_filename(new_title, original_ts))
        # Fall back to current time if the desired filename is already taken by a different note.
        if new_path.exists() and new_path.resolve() != path.resolve():
            new_path = self._assert_path_in_notes_dir(self._notes_dir / _make_filename(new_title, int(time.time())))

        path.write_text(self._dump_note(note), encoding="utf-8")
        if new_path.resolve() != path.resolve():
            path.rename(new_path)
        return note

    async def delete_note(self, note_id: str) -> bool:
        path = self._find_path_by_id(note_id)
        path.unlink()
        return True

    async def search_notes(
        self, query: str, tags: list[str] | None = None, limit: int = 50
    ) -> tuple[list[SearchResult], int]:
        if not query.strip():
            raise InvalidNoteDataError("Search query cannot be empty")

        query_lower = query.strip().lower()
        tag_filter = {tag.strip().lower() for tag in tags} if tags else set()

        results: list[SearchResult] = []
        for path in sorted(self._notes_dir.glob("*.md")):
            try:
                note = self._load_note(path, path.stem)
            except (InvalidNoteDataError, OSError):
                continue
            if tag_filter and not tag_filter.issubset(note.tags):
                continue
            relevance = calculate_relevance(query_lower, note)
            if relevance <= 0:
                continue
            truncated = note.content[:200] + "..." if len(note.content) > 200 else note.content
            results.append(
                SearchResult(
                    note_id=note.note_id,
                    title=note.title,
                    content=truncated,
                    tags=note.tags,
                    relevance_score=relevance,
                )
            )

        results.sort(key=lambda r: r.relevance_score, reverse=True)
        total_count = len(results)
        return results[:limit], total_count

    async def list_notes(self, limit: int = 100) -> tuple[list[Note], int]:
        all_notes: list[Note] = []
        for path in sorted(self._notes_dir.glob("*.md")):
            try:
                all_notes.append(self._load_note(path, path.stem))
            except (InvalidNoteDataError, OSError):
                continue
        total = len(all_notes)
        return all_notes[:limit], total

    async def add_tags(self, note_id: str, tags: list[str]) -> Note:
        path = self._find_path_by_id(note_id)
        note = self._load_note(path, note_id)
        extra = {tag.strip().lower() for tag in tags if tag.strip()}
        note.tags = sorted(set(note.tags) | extra)
        note.metadata.updated_at = datetime.now()
        path.write_text(self._dump_note(note), encoding="utf-8")
        return note

    async def get_tags(self) -> list[str]:
        all_tags: set[str] = set()
        for path in self._notes_dir.glob("*.md"):
            try:
                note = self._load_note(path, path.stem)
            except (InvalidNoteDataError, OSError):
                continue
            all_tags.update(note.tags)
        return sorted(all_tags)
