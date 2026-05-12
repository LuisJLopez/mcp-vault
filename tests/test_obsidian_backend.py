"""Tests for Obsidian filesystem backend."""

import re

import pytest

from mcp_notes.errors import InvalidNoteDataError, NoteNotFoundError
from mcp_notes.models import NoteCreateRequest
from mcp_notes.obsidian_backend import ObsidianBackend, _make_filename, _title_slug


@pytest.fixture
def vault_backend(tmp_path) -> ObsidianBackend:
    return ObsidianBackend(tmp_path)


class TestSlugHelpers:
    def test_basic_slug(self) -> None:
        assert _title_slug("AMD Q1 2026 Earnings") == "amd-q1-2026-earnings"

    def test_slug_strips_special_chars(self) -> None:
        assert _title_slug("Hello, World! (2026)") == "hello-world-2026"

    def test_slug_collapses_spaces(self) -> None:
        assert _title_slug("too   many   spaces") == "too-many-spaces"

    def test_slug_max_len(self) -> None:
        long = "a" * 100
        assert len(_title_slug(long)) <= 60

    def test_slug_empty_falls_back(self) -> None:
        assert _title_slug("!!!") == "note"

    def test_make_filename(self) -> None:
        fn = _make_filename("My Note", 1747079291)
        assert fn == "my-note-1747079291.md"


class TestObsidianCrud:
    @pytest.mark.asyncio
    async def test_create_read_roundtrip(self, vault_backend: ObsidianBackend) -> None:
        note = await vault_backend.create_note(NoteCreateRequest(title="T1", content="Body text", tags=["a", "b"]))
        loaded = await vault_backend.read_note(note.note_id)
        assert loaded.title == "T1"
        assert loaded.content == "Body text"
        assert set(loaded.tags) == {"a", "b"}

    @pytest.mark.asyncio
    async def test_create_uses_slug_filename(self, vault_backend: ObsidianBackend, tmp_path) -> None:
        note = await vault_backend.create_note(NoteCreateRequest(title="AMD Earnings 2026", content="body"))
        files = list((tmp_path / "mcp-notes").glob("*.md"))
        assert len(files) == 1
        # filename should be slug-ts.md, NOT a bare UUID
        assert re.match(r"amd-earnings-2026-\d{9,11}\.md", files[0].name), files[0].name
        # note_id in frontmatter is still a UUID
        assert re.match(r"[0-9a-f-]{36}", note.note_id)

    @pytest.mark.asyncio
    async def test_read_missing(self, vault_backend: ObsidianBackend) -> None:
        with pytest.raises(NoteNotFoundError):
            await vault_backend.read_note("00000000-0000-4000-8000-000000000001")

    @pytest.mark.asyncio
    async def test_read_unknown_id_raises_not_found(self, vault_backend: ObsidianBackend) -> None:
        # Unknown IDs raise NoteNotFoundError (no path traversal possible via frontmatter scan)
        with pytest.raises(NoteNotFoundError):
            await vault_backend.read_note("../evil")

    @pytest.mark.asyncio
    async def test_update_and_delete(self, vault_backend: ObsidianBackend) -> None:
        n = await vault_backend.create_note(NoteCreateRequest(title="X", content="old", tags=["t"]))
        u = await vault_backend.update_note(n.note_id, content="new")
        assert u.content == "new"
        assert await vault_backend.delete_note(n.note_id) is True
        with pytest.raises(NoteNotFoundError):
            await vault_backend.read_note(n.note_id)

    @pytest.mark.asyncio
    async def test_rename_updates_title_and_filename(self, vault_backend: ObsidianBackend, tmp_path) -> None:
        n = await vault_backend.create_note(NoteCreateRequest(title="Old Title", content="body"))
        renamed = await vault_backend.rename_note(n.note_id, "New Title")
        assert renamed.title == "New Title"
        # old file gone, new file present
        files = list((tmp_path / "mcp-notes").glob("*.md"))
        assert len(files) == 1
        assert files[0].name.startswith("new-title-")
        # still readable by same note_id
        loaded = await vault_backend.read_note(n.note_id)
        assert loaded.title == "New Title"

    @pytest.mark.asyncio
    async def test_rename_empty_title_raises(self, vault_backend: ObsidianBackend) -> None:
        n = await vault_backend.create_note(NoteCreateRequest(title="T", content="c"))
        with pytest.raises(InvalidNoteDataError):
            await vault_backend.rename_note(n.note_id, "   ")

    @pytest.mark.asyncio
    async def test_rename_missing_note_raises(self, vault_backend: ObsidianBackend) -> None:
        with pytest.raises(NoteNotFoundError):
            await vault_backend.rename_note("00000000-0000-4000-8000-000000000099", "X")

    @pytest.mark.asyncio
    async def test_symlink_in_notes_dir_is_ignored(self, vault_backend: ObsidianBackend, tmp_path) -> None:
        """A symlink inside mcp-notes/ pointing outside the vault must not be read."""
        import os

        secret = tmp_path.parent / "secret.md"
        secret.write_text(
            "---\nnote_id: evil\ntitle: Evil\ntags: []\ncreated_at: '2026-01-01T00:00:00'\nupdated_at: '2026-01-01T00:00:00'\n---\nshould not appear\n",
            encoding="utf-8",
        )
        link = tmp_path / "mcp-notes" / "symlink.md"
        os.symlink(secret, link)
        # list_notes must skip the symlink gracefully — no exception and no evil note
        notes, total = await vault_backend.list_notes()
        assert all(n.note_id != "evil" for n in notes)

    @pytest.mark.asyncio
    async def test_legacy_uuid_filename_still_readable(self, vault_backend: ObsidianBackend, tmp_path) -> None:
        """Files with legacy UUID filenames (pre-slug era) are still found and loaded."""
        import uuid
        from datetime import datetime

        import yaml

        nid = str(uuid.uuid4())
        fm = {
            "note_id": nid,
            "title": "Legacy",
            "tags": [],
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        content = f"---\n{yaml.safe_dump(fm).strip()}\n---\nbody\n"
        (tmp_path / "mcp-notes" / f"{nid}.md").write_text(content, encoding="utf-8")
        loaded = await vault_backend.read_note(nid)
        assert loaded.title == "Legacy"


class TestObsidianSearch:
    @pytest.mark.asyncio
    async def test_search_all_tags(self, vault_backend: ObsidianBackend) -> None:
        await vault_backend.create_note(NoteCreateRequest(title="Both", content="alpha", tags=["work", "urgent"]))
        await vault_backend.create_note(NoteCreateRequest(title="One", content="alpha", tags=["work"]))
        results, total = await vault_backend.search_notes("alpha", tags=["work", "urgent"])
        assert total == 1
        assert results[0].title == "Both"

    @pytest.mark.asyncio
    async def test_search_empty_query(self, vault_backend: ObsidianBackend) -> None:
        with pytest.raises(InvalidNoteDataError):
            await vault_backend.search_notes("   ")


class TestObsidianTags:
    @pytest.mark.asyncio
    async def test_add_tags_and_get_tags(self, vault_backend: ObsidianBackend) -> None:
        n = await vault_backend.create_note(NoteCreateRequest(title="T", content="c", tags=["x"]))
        await vault_backend.add_tags(n.note_id, ["y"])
        tags = await vault_backend.get_tags()
        assert tags == ["x", "y"]
