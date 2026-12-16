"""Small output helpers shared by the lion commands."""

from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path


def display_name(name: str) -> str:
    """Return ``name`` with non-printable characters escaped for terminal output.

    Args:
        name: Entry or component name to display.

    Returns:
        The name unchanged when all characters are printable, otherwise the
        ASCII-escaped form.
    """
    if all(character.isprintable() for character in name):
        return name
    return name.encode("unicode_escape").decode("ascii")


def display_path(path: Path, home: Path) -> str:
    """Return ``path`` abbreviated with ``~`` when it is below ``home``.

    Args:
        path: Path to display.
        home: Home directory used for abbreviation.

    Returns:
        A user-facing path string with non-printable characters escaped.
    """
    try:
        relative = path.relative_to(home)
    except ValueError:
        return display_name(str(path))
    if str(relative) == ".":
        return "~"
    return f"~/{display_name(str(relative))}"


def display_text(text: str, home: Path) -> str:
    """Abbreviate path-boundary occurrences of ``home`` inside a message.

    Args:
        text: Message to abbreviate.
        home: Home directory used for abbreviation.

    Returns:
        The message with ``home`` replaced by ``~`` when it appears as a path
        prefix; longer paths such as ``/home/ab`` are left unchanged.
    """
    home_text = str(home)
    if not home_text or home == home.parent:
        return text
    pattern = re.compile(r"(?<![A-Za-z0-9._/-])" + re.escape(home_text) + r"(?=$|[^A-Za-z0-9._-])")
    return pattern.sub("~", text)


def short_digest(digest: str) -> str:
    """Return the short hex form used in user-facing output.

    Args:
        digest: Full hexadecimal digest.

    Returns:
        The first 12 hexadecimal characters, without an ellipsis.
    """
    return digest[:12]


def short_hash(data: bytes) -> str:
    """Return the short SHA-256 form used in user-facing output.

    Args:
        data: Bytes to hash.

    Returns:
        The first 12 hexadecimal characters of the SHA-256 digest.
    """
    return short_digest(hashlib.sha256(data).hexdigest())


def color_enabled(no_color: bool) -> bool:
    """Return whether ANSI colors should be used.

    Args:
        no_color: Value of the ``--no-color`` option.

    Returns:
        ``True`` only for a TTY without ``NO_COLOR`` and without ``--no-color``.
    """
    return not no_color and "NO_COLOR" not in os.environ and sys.stdout.isatty()
