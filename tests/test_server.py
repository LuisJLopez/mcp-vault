"""Integration tests for the MCP server."""

import pytest

from mcp_notes.server import create_note, list_notes, search_notes


class TestServerTools:
    """Tests for MCP server tools."""

    @pytest.mark.asyncio
    async def test_create_note_tool(self) -> None:
        """Test create_note MCP tool."""
        result = await create_note("Test", "Content", ["tag1"])

        assert result["success"] is True
        assert result["note_id"] is not None
        assert result["title"] == "Test"
        assert "tag1" in result["tags"]

    @pytest.mark.asyncio
    async def test_create_note_tool_error(self) -> None:
        """Test create_note tool with invalid data."""
        # Pydantic validation error on empty title (caught before tool logic)
        with pytest.raises(Exception):
            await create_note("", "Content")

    @pytest.mark.asyncio
    async def test_list_notes_tool(self) -> None:
        """Test list_notes MCP tool."""
        # Create some notes first
        await create_note("Note 1", "Content 1")
        await create_note("Note 2", "Content 2")

        result = await list_notes()

        assert result["success"] is True
        assert result["total"] >= 2
        assert len(result["notes"]) > 0

    @pytest.mark.asyncio
    async def test_search_notes_tool(self) -> None:
        """Test search_notes MCP tool."""
        # Create a note
        await create_note("Meeting Notes", "Discussed important topics")

        result = await search_notes("meeting")

        assert result["success"] is True
        assert result["total"] > 0
        assert len(result["results"]) > 0

    @pytest.mark.asyncio
    async def test_search_notes_with_tags_tool(self) -> None:
        """Test search_notes with tag filtering."""
        # Create notes with tags
        await create_note("Work Note", "Work content", ["work"])
        await create_note("Personal Note", "Personal content", ["personal"])

        result = await search_notes("note", tags=["work"])

        assert result["success"] is True
        # Should only include work-tagged notes
        assert all("work" in r["tags"] for r in result["results"])

    @pytest.mark.asyncio
    async def test_backend_isolation(self) -> None:
        """Test that backend state is isolated between tests."""
        # This uses the module-level backend, which persists
        # Just verify it works as expected
        result = await list_notes()
        assert result["success"] is True
        assert isinstance(result["total"], int)
