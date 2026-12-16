"""Tests for the lion MCP server."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import cast

import pytest
from mcp import Client
from mcp.types import TextResourceContents
from typer.testing import CliRunner

from lion import server
from lion.cli import app
from lion.dash.registry import lock_entry
from lion.server import mcp
from lion.shlib.install import apply_install, plan_install
from lion.shlib.layout import ShlibLayout

runner = CliRunner()

TOKEN = "ghp_aB3dE5fG7hI9jK1lM3nO5pQ7rS9tU1vW"
URIS = {
    "lion://dash/entries",
    "lion://dash/locked",
    "lion://dash/unlocked",
    "lion://exports",
    "lion://shlibs",
}


@pytest.fixture
def anyio_backend() -> str:
    """Run async tests on asyncio."""
    return "asyncio"


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """Return a throwaway home with an original ``.zshrc``."""
    directory = tmp_path / "home"
    directory.mkdir()
    (directory / ".zshrc").write_text("export ORIGINAL=1\n", encoding="utf-8")
    return directory


@pytest.fixture
def installed(home: Path, monkeypatch: pytest.MonkeyPatch) -> ShlibLayout:
    """Install a throwaway home and point ``HOME`` at it."""
    layout = ShlibLayout(home)
    apply_install(plan_install(layout))
    layout.original.unlink()
    monkeypatch.setenv("HOME", str(layout.home))
    return layout


async def _read_text(client: Client, uri: str) -> str:
    """Return the text of one resource through the in-memory client."""
    result = await client.read_resource(uri)
    assert result.contents
    content = result.contents[0]
    assert isinstance(content, TextResourceContents)
    return content.text


def _payload(text: str) -> dict[str, object]:
    """Parse a resource document as a JSON object."""
    raw: object = json.loads(text)
    assert isinstance(raw, dict)
    return cast("dict[str, object]", raw)


async def _read_payload(client: Client, uri: str) -> tuple[str, dict[str, object]]:
    """Return the raw text and parsed payload of one resource."""
    text = await _read_text(client, uri)
    return text, _payload(text)


def _entries(payload: dict[str, object]) -> list[dict[str, object]]:
    """Return the entries list of a resource payload."""
    raw = payload["entries"]
    assert isinstance(raw, list)
    entries: list[dict[str, object]] = []
    for item in cast("list[object]", raw):
        assert isinstance(item, dict)
        entries.append(cast("dict[str, object]", item))
    return entries


def _entry(entries: list[dict[str, object]], name: str) -> dict[str, object]:
    """Return one entry by name."""
    for entry in entries:
        if entry["name"] == name:
            return entry
    raise AssertionError(f"missing entry {name!r}")


def _names(payload: dict[str, object]) -> list[str]:
    """Return the sorted entry names of a resource payload."""
    return [cast("str", entry["name"]) for entry in _entries(payload)]


def _codes(payload: dict[str, object]) -> list[str]:
    """Return the finding codes of a diagnosis payload."""
    raw = payload["findings"]
    assert isinstance(raw, list)
    codes: list[str] = []
    for item in cast("list[object]", raw):
        assert isinstance(item, dict)
        codes.append(cast("str", cast("dict[str, object]", item)["code"]))
    return codes


@pytest.mark.anyio
async def test_resources_are_listed(installed: ShlibLayout) -> None:
    """The server lists exactly the five metadata resources."""
    async with Client(mcp, raise_exceptions=True) as client:
        listing = await client.list_resources()
    assert {str(resource.uri) for resource in listing.resources} == URIS


@pytest.mark.anyio
async def test_shlibs_resource_lists_metadata_only(installed: ShlibLayout) -> None:
    """Shlib entries carry name, path, mode and symlink state, never contents."""
    regular = installed.shlibs / "10-env.sh"
    regular.write_text("export SECRET=1\n", encoding="utf-8")
    regular.chmod(0o640)
    (installed.shlibs / ".hidden.sh").write_text("hidden\n", encoding="utf-8")
    (installed.shlibs / "notes.txt").write_text("helper\n", encoding="utf-8")
    target = installed.home / "target.txt"
    target.write_text("target\n", encoding="utf-8")
    (installed.shlibs / "50-link.sh").symlink_to(target)

    async with Client(mcp, raise_exceptions=True) as client:
        text, payload = await _read_payload(client, "lion://shlibs")

    assert payload["state"] == "ok"
    entries = _entries(payload)
    assert _names(payload) == ["10-env.sh", "50-link.sh", "notes.txt"]
    env = _entry(entries, "10-env.sh")
    assert env["path"] == "~/.shlib/shlibs/10-env.sh"
    assert env["mode"] == "0640"
    assert env["symlink"] is False
    assert _entry(entries, "50-link.sh")["symlink"] is True
    assert "SECRET=1" not in text
    assert "helper" not in text


@pytest.mark.anyio
async def test_exports_resource_reports_modes_and_owner_only(installed: ShlibLayout) -> None:
    """Export entries expose owner-only state and never the value."""
    token = installed.exports / "GITHUB_TOKEN"
    token.write_text(TOKEN + "\n", encoding="utf-8")
    token.chmod(0o600)
    public = installed.exports / "PUBLIC_VALUE"
    public.write_text("plain\n", encoding="utf-8")
    public.chmod(0o644)

    async with Client(mcp, raise_exceptions=True) as client:
        text, payload = await _read_payload(client, "lion://exports")

    assert payload["state"] == "ok"
    entries = _entries(payload)
    assert _entry(entries, "GITHUB_TOKEN")["mode"] == "0600"
    assert _entry(entries, "GITHUB_TOKEN")["owner_only"] is True
    assert _entry(entries, "PUBLIC_VALUE")["mode"] == "0644"
    assert _entry(entries, "PUBLIC_VALUE")["owner_only"] is False
    assert TOKEN not in text


@pytest.mark.anyio
async def test_dash_resources_expose_entries_and_filters(installed: ShlibLayout) -> None:
    """Dash resources share one entry shape and lock filters stay disjoint."""
    dotfiles = installed.home / "dotfiles"
    dotfiles.mkdir()
    gitconfig = dotfiles / "gitconfig"
    gitconfig.write_text("value = 1\n", encoding="utf-8")
    shellrc = dotfiles / "shellrc"
    shellrc.write_text("export SHELL=1\n", encoding="utf-8")
    (installed.dash / "gitconfig").symlink_to(gitconfig)
    (installed.dash / "shellrc").symlink_to(shellrc)
    (installed.dash / "broken").symlink_to(installed.home / "missing")
    lock_entry(installed, "gitconfig")
    (installed.locks / "broken.lock").write_text("lock copy\n", encoding="utf-8")

    async with Client(mcp, raise_exceptions=True) as client:
        text, payload = await _read_payload(client, "lion://dash/entries")
        _, locked = await _read_payload(client, "lion://dash/locked")
        _, unlocked = await _read_payload(client, "lion://dash/unlocked")

    assert payload["state"] == "ok"
    entries = _entries(payload)
    assert _names(payload) == ["broken", "gitconfig", "shellrc"]
    assert _entry(entries, "gitconfig") == {
        "name": "gitconfig",
        "path": "~/.shlib/dash/gitconfig",
        "target": "~/dotfiles/gitconfig",
        "kind": "file",
        "locked": True,
    }
    assert _entry(entries, "shellrc")["locked"] is False
    assert _entry(entries, "broken")["kind"] == "broken"
    assert _names(locked) == ["broken", "gitconfig"]
    assert _names(unlocked) == ["shellrc"]
    assert "value = 1" not in text
    assert "export SHELL=1" not in text


@pytest.mark.anyio
async def test_missing_shlib_tree_yields_empty_resources(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A home without ``.shlib`` reports missing for every resource."""
    home = tmp_path / "empty-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))

    async with Client(mcp, raise_exceptions=True) as client:
        for uri in URIS:
            _, payload = await _read_payload(client, uri)
            assert payload["home"] == "~"
            assert payload["state"] == "missing"
            assert payload["error"] is None
            assert payload["entries"] == []


@pytest.mark.anyio
async def test_symlinked_shlibs_directory_is_an_error(installed: ShlibLayout, tmp_path: Path) -> None:
    """A symlinked ``shlibs`` directory yields an error state without a traceback."""
    installed.shlibs.rmdir()
    installed.shlibs.symlink_to(tmp_path / "elsewhere", target_is_directory=True)

    async with Client(mcp, raise_exceptions=True) as client:
        _, payload = await _read_payload(client, "lion://shlibs")

    assert payload["state"] == "error"
    assert payload["entries"] == []
    assert payload["error"] is not None


@pytest.mark.anyio
async def test_non_directory_dash_is_an_error(installed: ShlibLayout) -> None:
    """A regular file where ``dash`` belongs yields an error state."""
    installed.dash.rmdir()
    installed.dash.write_text("not a directory\n", encoding="utf-8")

    async with Client(mcp, raise_exceptions=True) as client:
        _, payload = await _read_payload(client, "lion://dash/entries")

    assert payload["state"] == "error"
    assert payload["entries"] == []
    assert payload["error"] is not None


@pytest.mark.anyio
async def test_diagnose_clean_install(installed: ShlibLayout) -> None:
    """A fresh installation diagnoses clean."""
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool("diagnose", {})

    assert not result.is_error
    assert result.structured_content is not None
    payload = cast("dict[str, object]", result.structured_content)
    assert payload["home"] == "~"
    assert payload["exit_code"] == 0
    assert payload["counts"] == {
        "findings": 0,
        "fixable": 0,
        "manual": 0,
        "warnings": 0,
        "errors": 0,
        "info": 0,
    }
    assert payload["findings"] == []
    status = payload["status"]
    assert isinstance(status, dict)
    assert cast("dict[str, object]", status)["installation"] == "installed"


@pytest.mark.anyio
async def test_symlinked_shlib_root_is_an_error_for_all_resources(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A symlinked ``~/.shlib`` root never gets followed by any resource."""
    real = home / "real-shlib"
    real.mkdir()
    (home / ".shlib").symlink_to(real, target_is_directory=True)
    monkeypatch.setenv("HOME", str(home))

    async with Client(mcp, raise_exceptions=True) as client:
        for uri in URIS:
            text, payload = await _read_payload(client, uri)
            assert payload["state"] == "error"
            assert payload["entries"] == []
            assert payload["error"] is not None
            assert "symlink" in str(payload["error"])
            assert str(home) not in text


@pytest.mark.anyio
async def test_non_directory_shlib_root_is_an_error(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A regular file at ``~/.shlib`` yields an error state, not missing."""
    (home / ".shlib").write_text("not a directory\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))

    async with Client(mcp, raise_exceptions=True) as client:
        _, payload = await _read_payload(client, "lion://shlibs")

    assert payload["state"] == "error"
    assert payload["entries"] == []
    assert payload["error"] is not None


@pytest.mark.anyio
async def test_unreadable_directory_resource_does_not_raise(
    installed: ShlibLayout, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A metadata error while checking a directory becomes an error payload."""
    original = Path.is_symlink

    def fail_is_symlink(self: Path) -> bool:
        if self == installed.shlibs:
            raise PermissionError("denied")
        return original(self)

    monkeypatch.setattr(Path, "is_symlink", fail_is_symlink)

    async with Client(mcp, raise_exceptions=True) as client:
        _, payload = await _read_payload(client, "lion://shlibs")

    assert payload["state"] == "error"
    assert payload["entries"] == []
    assert payload["error"] is not None
    assert "cannot be inspected" in str(payload["error"])


@pytest.mark.anyio
async def test_relative_dash_targets_are_normalized(installed: ShlibLayout) -> None:
    """Relative dash link targets are displayed lexically normalized."""
    dotfiles = installed.home / "dotfiles"
    dotfiles.mkdir()
    target = dotfiles / "gitconfig"
    target.write_text("value = 1\n", encoding="utf-8")
    (installed.dash / "gitconfig").symlink_to(Path("../../dotfiles/gitconfig"))

    async with Client(mcp, raise_exceptions=True) as client:
        _, payload = await _read_payload(client, "lion://dash/entries")

    assert _entry(_entries(payload), "gitconfig")["target"] == "~/dotfiles/gitconfig"


@pytest.mark.anyio
async def test_dash_entries_cover_non_file_kinds_and_hidden_entries(installed: ShlibLayout, home: Path) -> None:
    """Directory, other and non-link kinds are classified; hidden entries are skipped."""
    folder = home / "folder"
    folder.mkdir()
    fifo = home / "fifo"
    os.mkfifo(fifo)
    (installed.dash / "folder").symlink_to(folder)
    (installed.dash / "other").symlink_to(fifo)
    (installed.dash / "plain").write_text("x\n", encoding="utf-8")
    (installed.dash / ".hidden").symlink_to(folder)

    async with Client(mcp, raise_exceptions=True) as client:
        _, payload = await _read_payload(client, "lion://dash/entries")

    assert _names(payload) == ["folder", "other", "plain"]
    entries = _entries(payload)
    assert _entry(entries, "folder")["kind"] == "dir"
    assert _entry(entries, "other")["kind"] == "other"
    assert _entry(entries, "plain")["kind"] == "not-a-link"
    assert _entry(entries, "plain")["target"] is None


@pytest.mark.anyio
async def test_diagnose_without_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A home without shlib reports ``shlib.not_installed``."""
    home = tmp_path / "bare-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool("diagnose", {})

    assert not result.is_error
    assert result.structured_content is not None
    payload = cast("dict[str, object]", result.structured_content)
    assert payload["exit_code"] == 1
    assert "shlib.not_installed" in _codes(payload)


@pytest.mark.anyio
async def test_diagnose_reports_public_export_secret(installed: ShlibLayout) -> None:
    """A public export with a token is reported without its value."""
    path = installed.exports / "GITHUB_TOKEN"
    path.write_text(TOKEN + "\n", encoding="utf-8")
    path.chmod(0o644)

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool("diagnose", {})

    assert not result.is_error
    assert result.structured_content is not None
    payload = cast("dict[str, object]", result.structured_content)
    assert payload["exit_code"] == 1
    assert "exports.possible_secret" in _codes(payload)
    assert TOKEN not in repr(result.structured_content)
    assert TOKEN not in repr(result.content)


def test_cli_mcp_command_starts_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI mcp command forwards to the stdio server."""
    calls: list[bool] = []
    monkeypatch.setattr(server.mcp, "run", lambda: calls.append(True))
    result = runner.invoke(app, ["mcp"])
    assert result.exit_code == 0
    assert calls == [True]
