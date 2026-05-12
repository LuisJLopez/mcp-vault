"""Integration tests for the MCP server tools and CLI entrypoint."""

import pytest

from mcp_notes import server
from mcp_notes.backend import InMemoryBackend


@pytest.fixture
def isolated_backend(monkeypatch: pytest.MonkeyPatch) -> InMemoryBackend:
    """Fresh in-memory backend wired into ``mcp_notes.server``."""
    fresh = InMemoryBackend()
    monkeypatch.setattr(server, "backend", fresh)
    return fresh


class TestServerTools:
    @pytest.mark.asyncio
    async def test_create_note_tool(self, isolated_backend: InMemoryBackend) -> None:
        result = await server.create_note("Test", "Content", ["tag1"])
        assert result["success"] is True
        assert result["note_id"] is not None
        assert result["title"] == "Test"
        assert "tag1" in result["tags"]

    @pytest.mark.asyncio
    async def test_create_note_tool_error(self, isolated_backend: InMemoryBackend) -> None:
        result = await server.create_note("", "Content")
        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_read_update_delete_flow(self, isolated_backend: InMemoryBackend) -> None:
        c = await server.create_note("A", "body", [])
        nid = str(c["note_id"])
        r = await server.read_note(nid)
        assert r["success"] is True
        assert r["content"] == "body"
        u = await server.update_note(nid, content="new")
        assert u["success"] is True
        d = await server.delete_note(nid)
        assert d["success"] is True
        nf = await server.read_note(nid)
        assert nf["success"] is False

    @pytest.mark.asyncio
    async def test_list_notes_tool(self, isolated_backend: InMemoryBackend) -> None:
        await server.create_note("Note 1", "Content 1")
        await server.create_note("Note 2", "Content 2")
        result = await server.list_notes()
        assert result["success"] is True
        assert result["total"] >= 2

    @pytest.mark.asyncio
    async def test_list_notes_limit_clamp(self, isolated_backend: InMemoryBackend) -> None:
        res = await server.list_notes(limit=5000)
        assert res["success"] is True
        assert res["limit"] == 1000
        res2 = await server.list_notes(limit=0)
        assert res2["limit"] == 1

    @pytest.mark.asyncio
    async def test_search_notes_tool(self, isolated_backend: InMemoryBackend) -> None:
        await server.create_note("Meeting Notes", "Discussed important topics")
        result = await server.search_notes("meeting")
        assert result["success"] is True
        assert result["total"] > 0

    @pytest.mark.asyncio
    async def test_search_notes_error_empty_query(self, isolated_backend: InMemoryBackend) -> None:
        out = await server.search_notes("  ")
        assert out["success"] is False

    @pytest.mark.asyncio
    async def test_search_notes_limit_clamp(self, isolated_backend: InMemoryBackend) -> None:
        await server.create_note("L", "findme " * 5)
        hi = await server.search_notes("findme", limit=9999)
        assert hi["limit"] == 500
        lo = await server.search_notes("findme", limit=0)
        assert lo["limit"] == 1

    @pytest.mark.asyncio
    async def test_search_notes_with_tags_tool(self, isolated_backend: InMemoryBackend) -> None:
        await server.create_note("Work Note", "Work content", ["work"])
        await server.create_note("Personal Note", "Personal content", ["personal"])
        result = await server.search_notes("content", tags=["work"])
        assert result["success"] is True
        assert all("work" in r["tags"] for r in result["results"])

    @pytest.mark.asyncio
    async def test_rename_note_tool(self, isolated_backend: InMemoryBackend) -> None:
        c = await server.create_note("Old Name", "some content")
        nid = str(c["note_id"])
        result = await server.rename_note(nid, "New Name")
        assert result["success"] is True
        assert result["old_title"] == "Old Name"
        assert result["new_title"] == "New Name"
        r = await server.read_note(nid)
        assert r["title"] == "New Name"

    @pytest.mark.asyncio
    async def test_rename_note_missing(self, isolated_backend: InMemoryBackend) -> None:
        result = await server.rename_note("00000000-0000-4000-8000-000000000001", "X")
        assert result["success"] is False

    @pytest.mark.asyncio
    async def test_server_info_in_memory(self, isolated_backend: InMemoryBackend) -> None:
        result = await server.server_info()
        assert result["backend"] == "in_memory"
        assert result["persistent"] is False
        assert "warning" in result

    @pytest.mark.asyncio
    async def test_server_info_obsidian(self, tmp_path: object, monkeypatch: pytest.MonkeyPatch) -> None:
        from mcp_notes.obsidian_backend import ObsidianBackend

        obs = ObsidianBackend(tmp_path)  # type: ignore[arg-type]
        monkeypatch.setattr(server, "backend", obs)
        result = await server.server_info()
        assert result["backend"] == "obsidian"
        assert result["persistent"] is True
        assert "vault_path" in result

    @pytest.mark.asyncio
    async def test_add_tags_and_get_tags(self, isolated_backend: InMemoryBackend) -> None:
        c = await server.create_note("T", "c", ["a"])
        nid = str(c["note_id"])
        add = await server.add_tags(nid, ["b"])
        assert add["success"] is True
        assert "b" in add["tags"]
        gt = await server.get_tags()
        assert gt["success"] is True
        assert "a" in gt["tags"]
        assert "b" in gt["tags"]


class TestMain:
    def test_main_obsidian_backend_boot(self, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NOTES_BACKEND", "obsidian", prepend=False)
        monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path), prepend=False)

        def fake_run(**_kwargs: object) -> None:
            raise KeyboardInterrupt

        monkeypatch.setattr(server.mcp, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            server.main()
        assert exc.value.code == 0
        assert server.backend.__class__.__name__ == "ObsidianBackend"

    def test_main_invalid_backend_exit(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NOTES_BACKEND", "nope", prepend=False)
        with pytest.raises(SystemExit) as exc:
            server.main()
        assert exc.value.code == 1

    def test_main_obsidian_missing_vault_exit(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NOTES_BACKEND", "obsidian", prepend=False)
        monkeypatch.delenv("OBSIDIAN_VAULT_PATH", raising=False)
        monkeypatch.delenv("OBSIDIAN_VAULT", raising=False)
        with pytest.raises(SystemExit) as exc:
            server.main()
        assert exc.value.code == 1

    def test_main_keyboard_interrupt(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NOTES_BACKEND", "in_memory", prepend=False)

        def fake_run(**_kwargs: object) -> None:
            raise KeyboardInterrupt

        monkeypatch.setattr(server.mcp, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            server.main()
        assert exc.value.code == 0

    def test_main_fatal_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NOTES_BACKEND", "in_memory", prepend=False)

        def fake_run(**_kwargs: object) -> None:
            msg = "boom"
            raise RuntimeError(msg)

        monkeypatch.setattr(server.mcp, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            server.main()
        assert exc.value.code == 1

    def test_main_transport_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NOTES_BACKEND", "in_memory", prepend=False)
        monkeypatch.setenv("MCP_TRANSPORT", "sse", prepend=False)
        seen: dict[str, object] = {}

        def capture_run(**kwargs: object) -> None:
            seen.update(kwargs)
            raise KeyboardInterrupt

        monkeypatch.setattr(server.mcp, "run", capture_run)
        with pytest.raises(SystemExit):
            server.main()
        assert seen.get("transport") == "sse"
