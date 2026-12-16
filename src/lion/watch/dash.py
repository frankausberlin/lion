"""Dash source for ``lion watch``."""

from __future__ import annotations

import difflib
import stat
from pathlib import Path

from lion.output import display_name, display_path, short_hash
from lion.shlib.files import exists, link_target
from lion.shlib.layout import ShlibLayout
from lion.watch.errors import WatchError
from lion.watch.model import WatchFinding

SOURCE = "dash"


def collect_dash_findings(
    layout: ShlibLayout,
    *,
    render_diffs: bool = True,
    max_bytes: int | None = None,
) -> tuple[WatchFinding, ...]:
    """Compare locked dash entries against their lock copies.

    A missing dash or lock directory is silent. Symlinked or unreadable
    directories raise an error. A lock copy that is not a regular file is
    reported as an error finding and never followed.

    Args:
        layout: Paths below the selected home directory.
        render_diffs: Whether changed entries include the unified diff body.
            With ``False`` only the summary line is emitted.
        max_bytes: Optional size limit for lock and target content. Larger
            entries are reported without being read.

    Returns:
        Findings sorted by dash entry name.

    Raises:
        WatchError: If the dash directory is symlinked, not a directory or
            cannot be listed, or if the lock directory is symlinked or not a
            directory.
    """
    dash = layout.dash
    locks = layout.locks
    dash_ok = _ensure_directory(dash)
    locks_ok = _ensure_directory(locks)
    if not (dash_ok and locks_ok):
        return ()

    try:
        children = list(dash.iterdir())
    except OSError as exc:
        raise WatchError(f"cannot list {dash}: {exc}") from exc

    findings: list[WatchFinding] = []
    for child in sorted(children, key=lambda path: path.name):
        if child.name.startswith("."):
            continue
        lock = layout.lock_for(child.name)
        try:
            lock_exists = exists(lock)
        except OSError as exc:
            raise WatchError(f"cannot inspect {lock}: {exc}") from exc
        if not lock_exists:
            continue
        finding = _check_entry(layout, child.name, child, lock, render_diffs=render_diffs, max_bytes=max_bytes)
        if finding is not None:
            findings.append(finding)
    return tuple(findings)


def _ensure_directory(path: Path) -> bool:
    """Return whether a real directory exists, raising for a broken setup."""
    try:
        path_symlink = path.is_symlink()
        path_exists = path.exists()
        path_is_dir = path.is_dir() if not path_symlink and path_exists else False
    except OSError as exc:
        raise WatchError(f"cannot inspect {path}: {exc}") from exc
    if path_symlink:
        raise WatchError(f"{path} is a symlink; lion watch does not follow it")
    if not path_exists:
        return False
    if not path_is_dir:
        raise WatchError(f"{path} is not a directory")
    return True


def _check_entry(
    layout: ShlibLayout,
    name: str,
    entry: Path,
    lock: Path,
    *,
    render_diffs: bool,
    max_bytes: int | None = None,
) -> WatchFinding | None:
    """Return the finding for one locked dash entry, if any."""
    home = layout.home
    shown = display_name(name)
    try:
        lock_bad = lock.is_symlink() or not lock.is_file()
    except OSError as exc:
        return _read_error(name, f"cannot inspect lock {_show(lock, home)}: {exc}")
    if lock_bad:
        return WatchFinding(
            source=SOURCE,
            name=name,
            kind="lock_error",
            lines=(f"dash: {shown}: lock is not a regular file: {display_path(lock, home)}",),
            is_error=True,
        )

    try:
        entry_symlink = entry.is_symlink()
    except OSError as exc:
        return _read_error(name, f"cannot inspect {_show(entry, home)}: {exc}")
    if not entry_symlink:
        return WatchFinding(source=SOURCE, name=name, kind="not_symlink", lines=(f"dash: {shown}: not a symlink",))

    target = _link_target(entry)
    if target is None:
        return _read_error(name, f"cannot read link {_show(entry, home)}")
    try:
        status = entry.stat()
    except FileNotFoundError:
        return WatchFinding(
            source=SOURCE,
            name=name,
            kind="broken",
            lines=(f"dash: {shown}: broken link: {_show(target, home)}",),
        )
    except OSError as exc:
        return _read_error(name, f"cannot inspect {_show(target, home)}: {exc}")

    if not stat.S_ISREG(status.st_mode):
        return WatchFinding(
            source=SOURCE,
            name=name,
            kind="not_regular",
            lines=(f"dash: {shown}: target is not a regular file: {_show(target, home)}",),
        )

    try:
        lock_size = lock.stat().st_size
    except OSError as exc:
        return _read_error(name, f"cannot inspect lock {_show(lock, home)}: {exc}")
    if max_bytes is not None and (status.st_size > max_bytes or lock_size > max_bytes):
        return WatchFinding(
            source=SOURCE,
            name=name,
            kind="too_large",
            lines=(f"dash: {shown}: content exceeds {max_bytes} bytes",),
        )

    try:
        lock_data = lock.read_bytes()
    except OSError as exc:
        return _read_error(name, f"cannot read lock {_show(lock, home)}: {exc}")
    try:
        target_data = entry.read_bytes()
    except FileNotFoundError:
        return WatchFinding(
            source=SOURCE,
            name=name,
            kind="missing",
            lines=(f"dash: {shown}: target is missing: {_show(target, home)}",),
        )
    except OSError as exc:
        return _read_error(name, f"cannot read target {_show(target, home)}: {exc}")

    if lock_data == target_data:
        return None

    try:
        lock_text = _decode(lock_data)
        target_text = _decode(target_data)
    except UnicodeDecodeError:
        return WatchFinding(
            source=SOURCE,
            name=name,
            kind="binary_changed",
            lines=(
                f"dash: {shown}: binary content differs "
                f"(sha256 lock={short_hash(lock_data)} target={short_hash(target_data)})",
            ),
        )

    if not render_diffs:
        return WatchFinding(source=SOURCE, name=name, kind="changed", lines=(f"dash: {shown}: changed",))

    diff = difflib.unified_diff(
        lock_text.splitlines(keepends=True),
        target_text.splitlines(keepends=True),
        fromfile=f"lock: {display_path(lock, home)}",
        tofile=f"target: {display_path(entry.resolve(), home)}",
    )
    lines = [f"dash: {shown}: changed"]
    lines.extend(_without_newline(line) for line in diff)
    return WatchFinding(source=SOURCE, name=name, kind="changed", lines=tuple(lines))


def _read_error(name: str, reason: str) -> WatchFinding:
    """Return an error finding for a read problem."""
    return WatchFinding(
        source=SOURCE,
        name=name,
        kind="read_error",
        lines=(f"dash: {display_name(name)}: cannot read lock/target: {reason}",),
        is_error=True,
    )


def _decode(data: bytes) -> str:
    """Decode text content, treating NUL bytes as binary."""
    if b"\x00" in data:
        raise UnicodeDecodeError("utf-8", data, 0, 1, "NUL byte")
    return data.decode("utf-8")


def _without_newline(line: str) -> str:
    """Remove only a trailing newline from a diff line."""
    return line[:-1] if line.endswith("\n") else line


def _show(path: Path, home: Path) -> str:
    """Return a display path for a resolved or raw target."""
    return display_path(path, home)


def _link_target(path: Path) -> Path | None:
    """Return the immediate link target, or ``None`` if the link is unreadable."""
    try:
        return link_target(path)
    except OSError:
        return None
