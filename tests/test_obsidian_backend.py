"""Tests for Obsidian filesystem backend."""

import pytest

from mcp_notes.errors import InvalidNoteDataError, NoteNotFoundError
from mcp_notes.models import NoteCreateRequest
from mcp_notes.obsidian_backend import ObsidianBackend


@pytest.fixture
def vault_backend(tmp_path) -> ObsidianBackend:
    return ObsidianBackend(tmp_path)


class TestObsidianCrud:
    @pytest.mark.asyncio
    async def test_create_read_roundtrip(self, vault_backend: ObsidianBackend) -> None:
        note = await vault_backend.create_note(NoteCreateRequest(title="T1", content="Body text", tags=["a", "b"]))
        loaded = await vault_backend.read_note(note.note_id)
        assert loaded.title == "T1"
        assert loaded.content == "Body text"
        assert set(loaded.tags) == {"a", "b"}

    @pytest.mark.asyncio
    async def test_read_missing(self, vault_backend: ObsidianBackend) -> None:
        with pytest.raises(NoteNotFoundError):
            await vault_backend.read_note("00000000-0000-4000-8000-000000000001")

    @pytest.mark.asyncio
    async def test_read_invalid_id(self, vault_backend: ObsidianBackend) -> None:
        with pytest.raises(InvalidNoteDataError):
            await vault_backend.read_note("../evil")

    @pytest.mark.asyncio
    async def test_update_and_delete(self, vault_backend: ObsidianBackend) -> None:
        n = await vault_backend.create_note(NoteCreateRequest(title="X", content="old", tags=["t"]))
        u = await vault_backend.update_note(n.note_id, content="new")
        assert u.content == "new"
        assert await vault_backend.delete_note(n.note_id) is True
        with pytest.raises(NoteNotFoundError):
            await vault_backend.read_note(n.note_id)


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
