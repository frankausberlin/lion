"""Tests for the shared output helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from lion.output import color_enabled, display_name, display_path, display_text


def test_display_path_abbreviates_below_home(tmp_path: Path) -> None:
    """Paths below home are abbreviated with a tilde."""
    home = tmp_path / "home"
    path = home / ".shlib" / "exports" / "TOKEN"

    assert display_path(path, home) == "~/.shlib/exports/TOKEN"
    assert display_path(home, home) == "~"
    assert display_path(tmp_path / "other", home) == str(tmp_path / "other")


def test_display_path_escapes_control_characters(tmp_path: Path) -> None:
    """Non-printable characters in a path are escaped for terminal output."""
    home = tmp_path / "home"
    path = home / ".shlib" / "dash" / "bad\x1b\nname"

    rendered = display_path(path, home)

    assert "\x1b" not in rendered
    assert "\n" not in rendered
    assert "\\x1b\\n" in rendered


def test_display_text_respects_path_boundaries() -> None:
    """Only whole path prefixes are abbreviated, not longer sibling paths."""
    home = Path("/home/a")

    assert display_text("cannot read /home/a/.zshrc", home) == "cannot read ~/.zshrc"
    assert display_text("cannot read /home/ab/.zshrc", home) == "cannot read /home/ab/.zshrc"
    assert display_text("prefix /mnt/home/a/file", home) == "prefix /mnt/home/a/file"
    assert display_text("/home/a: denied", home) == "~: denied"


def test_display_text_leaves_root_home_unchanged() -> None:
    """A root home directory does not replace every slash in a message."""
    assert display_text("a/b/c", Path("/")) == "a/b/c"


def test_display_name_keeps_printable_names() -> None:
    """Ordinary names stay unchanged and control characters are escaped."""
    assert display_name("normal-name") == "normal-name"
    assert display_name("bad\nname") == "bad\\nname"


def test_color_enabled_source_priority(monkeypatch: pytest.MonkeyPatch) -> None:
    """Explicit disable, NO_COLOR and a non-tty all suppress colors."""
    assert not color_enabled(True)
    monkeypatch.setenv("NO_COLOR", "")
    assert not color_enabled(False)
