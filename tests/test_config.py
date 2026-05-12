"""Tests for runtime configuration helpers."""

from pathlib import Path

import pytest

from mcp_notes.config import (
    RuntimeSettings,
    _parse_backend_kind,
    _parse_log_level,
    _parse_transport,
    _repo_dotenv_path,
    create_backend,
    load_runtime_settings,
)
from mcp_notes.obsidian_backend import ObsidianBackend


def test_parse_log_level_defaults() -> None:
    assert _parse_log_level(None) == "INFO"
    assert _parse_log_level("debug") == "DEBUG"
    assert _parse_log_level("bogus") == "INFO"


def test_parse_transport_defaults() -> None:
    assert _parse_transport(None) == "stdio"
    assert _parse_transport("sse") == "sse"
    assert _parse_transport("streamable-http") == "streamable-http"
    assert _parse_transport("streamable_http") == "streamable-http"
    assert _parse_transport("http") == "streamable-http"
    assert _parse_transport("unknown") == "stdio"


def test_parse_backend_kind() -> None:
    assert _parse_backend_kind(None) == "in_memory"
    assert _parse_backend_kind("  ") == "in_memory"
    assert _parse_backend_kind("obsidian") == "obsidian"
    assert _parse_backend_kind("memory") == "in_memory"
    with pytest.raises(ValueError):
        _parse_backend_kind("sqlite")


def test_load_runtime_settings_vault(tmp_path) -> None:
    env = {
        "LOG_LEVEL": "WARNING",
        "NOTES_BACKEND": "in_memory",
        "MCP_TRANSPORT": "sse",
        "OBSIDIAN_VAULT_PATH": str(tmp_path),
    }
    s = load_runtime_settings(env)
    assert isinstance(s, RuntimeSettings)
    assert s.log_level == "WARNING"
    assert s.backend_kind == "in_memory"
    assert s.transport == "sse"
    assert s.obsidian_vault_path is not None
    assert s.obsidian_vault_path.resolve() == tmp_path.resolve()


def test_auto_obsidian_when_backend_unset_and_vault_is_dir(tmp_path) -> None:
    s = load_runtime_settings({"OBSIDIAN_VAULT_PATH": str(tmp_path)})
    assert s.backend_kind == "obsidian"
    assert isinstance(create_backend(s), ObsidianBackend)


def test_auto_in_memory_when_backend_unset_and_no_vault() -> None:
    s = load_runtime_settings({})
    assert s.backend_kind == "in_memory"


def test_auto_in_memory_when_backend_unset_vault_not_dir(tmp_path) -> None:
    f = tmp_path / "x.txt"
    f.write_text("a", encoding="utf-8")
    s = load_runtime_settings({"OBSIDIAN_VAULT_PATH": str(f)})
    assert s.backend_kind == "in_memory"


def test_create_backend_in_memory() -> None:
    s = load_runtime_settings({"NOTES_BACKEND": "in_memory"})
    b = create_backend(s)
    from mcp_notes.backend import InMemoryBackend

    assert isinstance(b, InMemoryBackend)


def test_create_backend_obsidian(tmp_path) -> None:
    s = load_runtime_settings({"NOTES_BACKEND": "obsidian", "OBSIDIAN_VAULT_PATH": str(tmp_path)})
    b = create_backend(s)
    assert isinstance(b, ObsidianBackend)


def test_create_backend_obsidian_missing_path() -> None:
    s = load_runtime_settings({"NOTES_BACKEND": "obsidian"})
    with pytest.raises(ValueError, match="OBSIDIAN_VAULT_PATH"):
        create_backend(s)


def test_create_backend_obsidian_not_dir(tmp_path) -> None:
    f = tmp_path / "file.txt"
    f.write_text("x", encoding="utf-8")
    s = load_runtime_settings({"NOTES_BACKEND": "obsidian", "OBSIDIAN_VAULT_PATH": str(f)})
    with pytest.raises(ValueError, match="not a directory"):
        create_backend(s)


def test_repo_dotenv_path_finds_sibling_env(tmp_path: Path) -> None:
    pkg = tmp_path / "src" / "mcp_notes"
    pkg.mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    (tmp_path / ".env").write_text("OBSIDIAN_VAULT_PATH=/vault\n", encoding="utf-8")
    assert _repo_dotenv_path(pkg) == tmp_path / ".env"


def test_repo_dotenv_path_none_without_pyproject(tmp_path: Path) -> None:
    pkg = tmp_path / "standalone" / "mcp_notes"
    pkg.mkdir(parents=True)
    (tmp_path / ".env").write_text("X=1\n", encoding="utf-8")
    assert _repo_dotenv_path(pkg) is None


def test_repo_dotenv_path_none_without_env(tmp_path: Path) -> None:
    pkg = tmp_path / "src" / "mcp_notes"
    pkg.mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    assert _repo_dotenv_path(pkg) is None
