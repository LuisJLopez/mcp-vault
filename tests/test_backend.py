"""Tests for the note backend implementation."""

import pytest

from mcp_notes.backend import InMemoryBackend
from mcp_notes.errors import (
    InvalidNoteDataError,
    NoteNotFoundError,
)
from mcp_notes.models import NoteCreateRequest


@pytest.fixture
async def backend() -> InMemoryBackend:
    """Create a fresh backend instance for each test."""
    return InMemoryBackend()


class TestCreateNote:
    """Tests for note creation."""

    @pytest.mark.asyncio
    async def test_create_note_success(self, backend: InMemoryBackend) -> None:
        """Test successful note creation."""
        request = NoteCreateRequest(title="Test Note", content="Test content", tags=["test", "example"])
        note = await backend.create_note(request)

        assert note.title == "Test Note"
        assert note.content == "Test content"
        assert "test" in note.tags
        assert "example" in note.tags
        assert note.metadata.word_count == 2
        assert note.metadata.char_count == 12

    @pytest.mark.asyncio
    async def test_create_note_empty_title(self, backend: InMemoryBackend) -> None:
        """Test that empty title raises a Pydantic ValidationError."""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            NoteCreateRequest(title="", content="Content")

    @pytest.mark.asyncio
    async def test_create_note_empty_content(self, backend: InMemoryBackend) -> None:
        """Test that empty content raises error."""
        # Backend validates content (Pydantic just validates title for min length)
        request = NoteCreateRequest(title="Title", content="   ")
        with pytest.raises(InvalidNoteDataError):
            await backend.create_note(request)

    @pytest.mark.asyncio
    async def test_create_note_whitespace_normalization(self, backend: InMemoryBackend) -> None:
        """Test that whitespace is normalized."""
        request = NoteCreateRequest(title="  Title  ", content="  Content  ", tags=["  TAG  ", "Another"])
        note = await backend.create_note(request)

        assert note.title == "Title"
        assert note.content == "Content"
        assert "tag" in note.tags  # Normalized to lowercase
        assert "another" in note.tags

    @pytest.mark.asyncio
    async def test_create_note_duplicate_tags(self, backend: InMemoryBackend) -> None:
        """Test that duplicate tags are deduplicated."""
        request = NoteCreateRequest(title="Title", content="Content", tags=["tag", "TAG", "tag"])
        note = await backend.create_note(request)

        assert note.tags.count("tag") == 1


class TestReadNote:
    """Tests for reading notes."""

    @pytest.mark.asyncio
    async def test_read_note_success(self, backend: InMemoryBackend) -> None:
        """Test successful note reading."""
        created = await backend.create_note(NoteCreateRequest(title="Test", content="Content"))
        read = await backend.read_note(created.note_id)

        assert read.note_id == created.note_id
        assert read.title == created.title
        assert read.content == created.content

    @pytest.mark.asyncio
    async def test_read_note_not_found(self, backend: InMemoryBackend) -> None:
        """Test reading non-existent note raises error."""
        with pytest.raises(NoteNotFoundError):
            await backend.read_note("nonexistent-id")


class TestUpdateNote:
    """Tests for updating notes."""

    @pytest.mark.asyncio
    async def test_update_note_content(self, backend: InMemoryBackend) -> None:
        """Test updating note content."""
        created = await backend.create_note(NoteCreateRequest(title="Test", content="Original"))
        updated = await backend.update_note(created.note_id, content="Updated")

        assert updated.content == "Updated"
        assert updated.metadata.updated_at > created.metadata.created_at

    @pytest.mark.asyncio
    async def test_update_note_tags(self, backend: InMemoryBackend) -> None:
        """Test updating note tags."""
        created = await backend.create_note(NoteCreateRequest(title="Test", content="Content", tags=["old"]))
        updated = await backend.update_note(created.note_id, tags=["new", "tags"])

        assert "new" in updated.tags
        assert "tags" in updated.tags
        assert "old" not in updated.tags

    @pytest.mark.asyncio
    async def test_update_note_empty_content_fails(self, backend: InMemoryBackend) -> None:
        """Test that updating to empty content fails."""
        created = await backend.create_note(NoteCreateRequest(title="Test", content="Content"))
        with pytest.raises(InvalidNoteDataError):
            await backend.update_note(created.note_id, content="")

    @pytest.mark.asyncio
    async def test_update_nonexistent_note(self, backend: InMemoryBackend) -> None:
        """Test updating non-existent note raises error."""
        with pytest.raises(NoteNotFoundError):
            await backend.update_note("nonexistent", content="New content")


class TestDeleteNote:
    """Tests for deleting notes."""

    @pytest.mark.asyncio
    async def test_delete_note_success(self, backend: InMemoryBackend) -> None:
        """Test successful note deletion."""
        created = await backend.create_note(NoteCreateRequest(title="Test", content="Content"))
        result = await backend.delete_note(created.note_id)

        assert result is True

        # Verify note is gone
        with pytest.raises(NoteNotFoundError):
            await backend.read_note(created.note_id)

    @pytest.mark.asyncio
    async def test_delete_nonexistent_note(self, backend: InMemoryBackend) -> None:
        """Test deleting non-existent note raises error."""
        with pytest.raises(NoteNotFoundError):
            await backend.delete_note("nonexistent")


class TestSearchNotes:
    """Tests for searching notes."""

    @pytest.fixture
    async def populated_backend(self) -> InMemoryBackend:
        """Create backend with test data."""
        backend = InMemoryBackend()
        await backend.create_note(
            NoteCreateRequest(
                title="Meeting Notes",
                content="Discussed Q2 roadmap and budget allocation",
                tags=["work", "meeting"],
            )
        )
        await backend.create_note(
            NoteCreateRequest(
                title="Personal Goals",
                content="Learn Python and machine learning",
                tags=["personal", "learning"],
            )
        )
        await backend.create_note(
            NoteCreateRequest(
                title="Project Planning",
                content="New project about AI-powered notes",
                tags=["work", "ai"],
            )
        )
        return backend

    @pytest.mark.asyncio
    async def test_search_by_title(self, populated_backend: InMemoryBackend) -> None:
        """Test searching by note title."""
        results, total = await populated_backend.search_notes("Meeting")

        assert total > 0
        assert results[0].title == "Meeting Notes"

    @pytest.mark.asyncio
    async def test_search_by_content(self, populated_backend: InMemoryBackend) -> None:
        """Test searching by note content."""
        results, total = await populated_backend.search_notes("roadmap")

        assert total > 0
        assert any("roadmap" in r.content.lower() for r in results)

    @pytest.mark.asyncio
    async def test_search_with_tag_filter(self, populated_backend: InMemoryBackend) -> None:
        """Test searching with tag filter."""
        results, total = await populated_backend.search_notes("work", tags=["work"])

        # Should only return work-tagged notes
        assert all("work" in r.tags for r in results)

    @pytest.mark.asyncio
    async def test_search_tag_filter_requires_all_tags(self, backend: InMemoryBackend) -> None:
        """Notes must match every filter tag (AND semantics)."""
        await backend.create_note(NoteCreateRequest(title="Both", content="alpha", tags=["work", "urgent"]))
        await backend.create_note(NoteCreateRequest(title="WorkOnly", content="alpha", tags=["work"]))
        results, total = await backend.search_notes("alpha", tags=["work", "urgent"])
        assert total == 1
        assert results[0].title == "Both"

    @pytest.mark.asyncio
    async def test_search_no_results(self, populated_backend: InMemoryBackend) -> None:
        """Test search with no matching results."""
        results, total = await populated_backend.search_notes("nonexistent-query")

        assert total == 0
        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_empty_query(self, backend: InMemoryBackend) -> None:
        """Test that empty query raises error."""
        with pytest.raises(InvalidNoteDataError):
            await backend.search_notes("")

    @pytest.mark.asyncio
    async def test_search_respects_limit(self, populated_backend: InMemoryBackend) -> None:
        """Test that search respects result limit."""
        # Create many notes
        for i in range(10):
            await populated_backend.create_note(
                NoteCreateRequest(
                    title=f"Test Note {i}",
                    content="Testable content for search",
                )
            )

        results, total = await populated_backend.search_notes("test", limit=5)

        assert len(results) <= 5


class TestListNotes:
    """Tests for listing notes."""

    @pytest.mark.asyncio
    async def test_list_empty_vault(self, backend: InMemoryBackend) -> None:
        """Test listing notes in empty vault."""
        notes, total = await backend.list_notes()

        assert total == 0
        assert len(notes) == 0

    @pytest.mark.asyncio
    async def test_list_notes(self, backend: InMemoryBackend) -> None:
        """Test listing notes."""
        for i in range(5):
            await backend.create_note(NoteCreateRequest(title=f"Note {i}", content=f"Content {i}"))

        notes, total = await backend.list_notes()

        assert total == 5
        assert len(notes) == 5

    @pytest.mark.asyncio
    async def test_list_respects_limit(self, backend: InMemoryBackend) -> None:
        """Test that list respects limit."""
        for i in range(10):
            await backend.create_note(NoteCreateRequest(title=f"Note {i}", content=f"Content {i}"))

        notes, total = await backend.list_notes(limit=5)

        assert len(notes) == 5
        assert total == 10


class TestTagManagement:
    """Tests for tag operations."""

    @pytest.mark.asyncio
    async def test_add_tags_to_note(self, backend: InMemoryBackend) -> None:
        """Test adding tags to a note."""
        created = await backend.create_note(NoteCreateRequest(title="Test", content="Content", tags=["existing"]))
        updated = await backend.add_tags(created.note_id, ["new", "tags"])

        assert "existing" in updated.tags
        assert "new" in updated.tags
        assert "tags" in updated.tags

    @pytest.mark.asyncio
    async def test_add_tags_nonexistent_note(self, backend: InMemoryBackend) -> None:
        """Test adding tags to non-existent note raises error."""
        with pytest.raises(NoteNotFoundError):
            await backend.add_tags("nonexistent", ["tag"])

    @pytest.mark.asyncio
    async def test_get_all_tags(self, backend: InMemoryBackend) -> None:
        """Test getting all unique tags."""
        await backend.create_note(NoteCreateRequest(title="Note 1", content="Content", tags=["work", "urgent"]))
        await backend.create_note(NoteCreateRequest(title="Note 2", content="Content", tags=["personal", "work"]))

        tags = await backend.get_tags()

        assert len(tags) == 3
        assert "work" in tags
        assert "urgent" in tags
        assert "personal" in tags
        assert tags == sorted(tags)  # Should be sorted

    @pytest.mark.asyncio
    async def test_get_tags_empty_vault(self, backend: InMemoryBackend) -> None:
        """Test getting tags from empty vault."""
        tags = await backend.get_tags()

        assert len(tags) == 0


class TestRenameNote:
    """Tests for rename_note on InMemoryBackend."""

    @pytest.mark.asyncio
    async def test_rename_success(self, backend: InMemoryBackend) -> None:
        note = await backend.create_note(NoteCreateRequest(title="Old", content="body"))
        renamed = await backend.rename_note(note.note_id, "New Title")
        assert renamed.title == "New Title"
        assert renamed.note_id == note.note_id

    @pytest.mark.asyncio
    async def test_rename_persists(self, backend: InMemoryBackend) -> None:
        note = await backend.create_note(NoteCreateRequest(title="Old", content="body"))
        await backend.rename_note(note.note_id, "Persisted")
        loaded = await backend.read_note(note.note_id)
        assert loaded.title == "Persisted"

    @pytest.mark.asyncio
    async def test_rename_empty_title_raises(self, backend: InMemoryBackend) -> None:
        note = await backend.create_note(NoteCreateRequest(title="T", content="c"))
        with pytest.raises(InvalidNoteDataError):
            await backend.rename_note(note.note_id, "   ")

    @pytest.mark.asyncio
    async def test_rename_missing_note_raises(self, backend: InMemoryBackend) -> None:
        with pytest.raises(NoteNotFoundError):
            await backend.rename_note("nonexistent-id", "New")
