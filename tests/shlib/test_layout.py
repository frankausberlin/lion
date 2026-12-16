"""Tests for the shlib layout helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from lion.shlib.errors import ShlibError
from lion.shlib.layout import ShlibLayout


def test_from_option_expands_home(tmp_path: Path) -> None:
    """Normal paths are expanded and resolved."""
    layout = ShlibLayout.from_option(str(tmp_path))

    assert layout.home == tmp_path.resolve()


def test_from_option_reports_unknown_user(monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed tilde expansion becomes a ShlibError, not a traceback."""

    def fail_expanduser(self: Path) -> Path:
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setattr(Path, "expanduser", fail_expanduser)

    with pytest.raises(ShlibError, match="cannot determine the home directory"):
        ShlibLayout.from_option("~nosuchuser")


def test_from_option_reports_resolve_runtime_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A RuntimeError while resolving becomes a ShlibError."""

    def fail_resolve(self: Path) -> Path:
        raise RuntimeError("Symlink loop")

    monkeypatch.setattr(Path, "resolve", fail_resolve)

    with pytest.raises(ShlibError, match="cannot resolve home directory"):
        ShlibLayout.from_option(str(tmp_path))
