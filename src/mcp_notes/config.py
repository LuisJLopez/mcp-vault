"""Runtime configuration from environment variables (and optional ``.env``)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

from .backend import BaseNoteBackend, InMemoryBackend
from .obsidian_backend import ObsidianBackend

BackendKind = Literal["in_memory", "obsidian"]
Transport = Literal["stdio", "sse", "streamable-http"]


@dataclass(frozen=True)
class RuntimeSettings:
    """Resolved server settings."""

    log_level: str
    backend_kind: BackendKind
    transport: Transport
    obsidian_vault_path: Path | None


def _parse_log_level(raw: str | None) -> str:
    if not raw:
        return "INFO"
    upper = raw.strip().upper()
    allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    return upper if upper in allowed else "INFO"


def _parse_backend_kind(raw: str | None) -> BackendKind:
    """Parse an explicit ``NOTES_BACKEND`` value (non-empty string)."""
    if raw is None or not str(raw).strip():
        return "in_memory"
    r = str(raw).strip().lower()
    if r in ("in_memory", "mem", "memory"):
        return "in_memory"
    if r == "obsidian":
        return "obsidian"
    msg = f"Unsupported NOTES_BACKEND: {raw!r}. Use 'in_memory' or 'obsidian'."
    raise ValueError(msg)


def _effective_backend_kind(env: Mapping[str, str], vault: Path | None) -> BackendKind:
    """Resolve backend: explicit ``NOTES_BACKEND`` wins; else Obsidian if vault path is a directory."""
    raw = env.get("NOTES_BACKEND")
    if raw is not None and str(raw).strip():
        return _parse_backend_kind(raw)
    if vault is not None:
        try:
            root = vault.expanduser().resolve()
        except OSError:
            return "in_memory"
        if root.is_dir():
            return "obsidian"
    return "in_memory"


def _parse_transport(raw: str | None) -> Transport:
    if not raw or not str(raw).strip():
        return "stdio"
    r = str(raw).strip().lower()
    aliases: dict[str, Transport] = {
        "stdio": "stdio",
        "sse": "sse",
        "streamable-http": "streamable-http",
        "streamable_http": "streamable-http",
        "http": "streamable-http",
    }
    if r not in aliases:
        import logging

        logging.getLogger(__name__).warning(
            "Unknown MCP_TRANSPORT %r — falling back to 'stdio'. Valid values: %s",
            raw,
            ", ".join(sorted(aliases)),
        )
    return aliases.get(r, "stdio")


def load_runtime_settings(environ: Mapping[str, str] | None = None) -> RuntimeSettings:
    """Build settings from ``environ`` (defaults to ``os.environ``)."""
    env: Mapping[str, str] = environ if environ is not None else os.environ
    vault_raw = env.get("OBSIDIAN_VAULT_PATH") or env.get("OBSIDIAN_VAULT")
    vault = Path(vault_raw).expanduser() if vault_raw else None
    return RuntimeSettings(
        log_level=_parse_log_level(env.get("LOG_LEVEL")),
        backend_kind=_effective_backend_kind(env, vault),
        transport=_parse_transport(env.get("MCP_TRANSPORT")),
        obsidian_vault_path=vault,
    )


def _repo_dotenv_path(package_dir: Path) -> Path | None:
    """Return ``.env`` next to ``pyproject.toml`` when walking up from ``package_dir``.

    MCP hosts (e.g. Claude Desktop) often start the server with a working directory that
    is not the git checkout, so ``load_dotenv()`` alone never sees ``mcp-vault/.env``. Loading
    the repo's ``.env`` when it sits beside this package's project root fixes that.
    """
    for ancestor in package_dir.parents:
        if (ancestor / "pyproject.toml").is_file() and (ancestor / ".env").is_file():
            return ancestor / ".env"
    return None


def apply_dotenv() -> None:
    """Load variables from a local ``.env`` file into the process environment."""
    load_dotenv()
    repo_env = _repo_dotenv_path(Path(__file__).resolve().parent)
    if repo_env is not None:
        load_dotenv(dotenv_path=repo_env, override=False)


def create_backend(settings: RuntimeSettings) -> BaseNoteBackend:
    """Instantiate the configured storage backend."""
    if settings.backend_kind == "in_memory":
        return InMemoryBackend()
    if settings.backend_kind == "obsidian":
        if settings.obsidian_vault_path is None:
            raise ValueError(
                "NOTES_BACKEND=obsidian requires OBSIDIAN_VAULT_PATH to be set to an existing vault directory."
            )
        root = settings.obsidian_vault_path.expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"Obsidian vault path is not a directory: {root}")
        return ObsidianBackend(root)
    raise RuntimeError(f"Unsupported backend: {settings.backend_kind!r}")  # pragma: no cover
