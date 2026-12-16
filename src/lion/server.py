"""MCP server for lion with metadata-only resources and diagnosis."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from mcp.server import MCPServer

from lion.dash.errors import DashError
from lion.dash.registry import KIND_FILE, DashEntry, list_entries
from lion.doctor.checks import collect_diagnosis
from lion.doctor.model import ERROR, INFO, WARNING, DiagnosisReport, Finding
from lion.output import display_path, display_text
from lion.shlib.files import file_entries
from lion.shlib.layout import ShlibLayout

mcp = MCPServer("lion")


class FindingPayload(TypedDict):
    """One diagnosis finding without any file contents."""

    code: str
    severity: str
    summary: str
    path: str | None
    line: int | None
    fixable: bool
    detail: str | None
    hint: str | None


class CountsPayload(TypedDict):
    """Aggregate counts for a diagnosis report."""

    findings: int
    fixable: int
    manual: int
    warnings: int
    errors: int
    info: int


class StatusPayload(TypedDict):
    """Installation status without file contents."""

    installation: str
    zshrc: str
    zshrc_detail: str | None
    exports: int
    owner_only_exports: int
    shlibs: int
    original_exists: bool
    unsorted_exists: bool
    backups: int


class DiagnosisPayload(TypedDict):
    """Payload returned by the ``diagnose`` tool."""

    home: str
    exit_code: int
    counts: CountsPayload
    status: StatusPayload
    findings: list[FindingPayload]


class FileEntryPayload(TypedDict):
    """One file entry in the ``shlibs`` or ``exports`` resource."""

    name: str
    path: str
    mode: str | None
    symlink: bool
    owner_only: NotRequired[bool]


class DashEntryPayload(TypedDict):
    """One dash register entry."""

    name: str
    path: str
    target: str | None
    kind: str
    locked: bool


class ResourcePayload[EntryT](TypedDict):
    """Common envelope for all lion resources."""

    home: str
    state: str
    error: str | None
    entries: list[EntryT]


@mcp.resource("lion://shlibs", mime_type="application/json")
def shlibs_resource() -> str:
    """List non-hidden regular shlib files with metadata only."""
    return _file_resource(_layout().shlibs, exports=False)


@mcp.resource("lion://exports", mime_type="application/json")
def exports_resource() -> str:
    """List non-hidden export files with mode and owner-only state."""
    return _file_resource(_layout().exports, exports=True)


@mcp.resource("lion://dash/entries", mime_type="application/json")
def dash_entries_resource() -> str:
    """List all direct, non-hidden dash entries with metadata only."""
    return _dash_resource("all")


@mcp.resource("lion://dash/locked", mime_type="application/json")
def dash_locked_resource() -> str:
    """List dash entries that have a lock copy."""
    return _dash_resource("locked")


@mcp.resource("lion://dash/unlocked", mime_type="application/json")
def dash_unlocked_resource() -> str:
    """List lockable dash entries without a lock copy."""
    return _dash_resource("unlocked")


@mcp.tool()
def diagnose() -> DiagnosisPayload:
    """Diagnose shlib, dash, lock and secret state; metadata only."""
    return _diagnosis_payload(collect_diagnosis(_layout()))


def _layout() -> ShlibLayout:
    """Return the layout for the current user's home directory."""
    return ShlibLayout.from_option(None)


def _directory_state(path: Path) -> tuple[str | None, str | None]:
    """Return ``(state, reason)`` for an unusable directory, else ``(None, None)``."""
    try:
        if path.is_symlink():
            return "error", "symlink"
        if not path.exists():
            return "missing", None
        if not path.is_dir():
            return "error", "not-directory"
    except OSError:
        return "error", "unreadable"
    return None, None


def _error_text(path: Path, error: Exception, home: Path) -> str:
    """Return a path and error message without file contents or a raw home."""
    return f"{display_path(path, home)}: {display_text(str(error), home)}"


def _directory_error(path: Path, reason: str | None, home: Path) -> str:
    """Return a value-free error message for an unusable directory."""
    display = display_path(path, home)
    if reason == "symlink":
        return f"{display} is a symlink; lion does not follow it"
    if reason == "unreadable":
        return f"{display} cannot be inspected"
    return f"{display} is not a usable directory"


def _target_state(layout: ShlibLayout, directory: Path) -> tuple[str | None, str | None]:
    """Return the resource state and error after checking ``~/.shlib`` itself."""
    root_state, root_reason = _directory_state(layout.root)
    if root_state == "error":
        return "error", _directory_error(layout.root, root_reason, layout.home)
    if root_state == "missing":
        return "missing", None
    directory_state, reason = _directory_state(directory)
    if directory_state == "error":
        return "error", _directory_error(directory, reason, layout.home)
    if directory_state == "missing":
        return "missing", None
    return None, None


def _is_symlink(path: Path) -> bool:
    """Return whether ``path`` is a symlink without raising on metadata errors."""
    try:
        return path.is_symlink()
    except OSError:
        return False


def _file_mode(path: Path) -> int | None:
    """Return permission bits for ``path`` or ``None`` when they cannot be read."""
    try:
        return stat.S_IMODE(path.stat().st_mode)
    except OSError:
        return None


def _file_payload(path: Path, home: Path, *, exports: bool) -> FileEntryPayload:
    """Return metadata for one file entry."""
    mode = _file_mode(path)
    payload = FileEntryPayload(
        name=path.name,
        path=display_path(path, home),
        mode=f"{mode:04o}" if mode is not None else None,
        symlink=_is_symlink(path),
    )
    if exports:
        payload["owner_only"] = mode is not None and mode & 0o077 == 0
    return payload


def _dash_entry_payload(entry: DashEntry, home: Path) -> DashEntryPayload:
    """Return metadata for one dash entry."""
    return DashEntryPayload(
        name=entry.name,
        path=display_path(entry.path, home),
        target=display_path(entry.target, home) if entry.target is not None else None,
        kind=entry.kind,
        locked=entry.locked,
    )


def _file_resource(directory: Path, *, exports: bool) -> str:
    """Return the JSON resource for a shlib or export directory."""
    layout = _layout()
    home = layout.home
    state, error = _target_state(layout, directory)
    if state is not None:
        empty: list[FileEntryPayload] = []
        return _json(_resource_payload(home, state, empty, error))
    try:
        entries = file_entries(directory)
    except OSError as exc:
        empty = []
        return _json(_resource_payload(home, "error", empty, _error_text(directory, exc, home)))
    payloads = [_file_payload(entry, home, exports=exports) for entry in entries]
    return _json(_resource_payload(home, "ok", payloads))


def _dash_resource(filter_name: Literal["all", "locked", "unlocked"]) -> str:
    """Return the JSON resource for the dash register and its lock filter."""
    layout = _layout()
    home = layout.home
    state, error = _target_state(layout, layout.dash)
    if state is not None:
        empty: list[DashEntryPayload] = []
        return _json(_resource_payload(home, state, empty, error))
    try:
        entries = list_entries(layout)
    except DashError as exc:
        empty = []
        return _json(_resource_payload(home, "error", empty, _error_text(layout.dash, exc, home)))
    if filter_name == "locked":
        entries = tuple(entry for entry in entries if entry.locked)
    elif filter_name == "unlocked":
        entries = tuple(entry for entry in entries if entry.kind == KIND_FILE and not entry.locked)
    payloads = [_dash_entry_payload(entry, home) for entry in entries]
    return _json(_resource_payload(home, "ok", payloads))


def _resource_payload[EntryT](
    home: Path,
    state: str,
    entries: list[EntryT],
    error: str | None = None,
) -> ResourcePayload[EntryT]:
    """Return the common resource envelope."""
    return ResourcePayload(
        home=display_path(home, home),
        state=state,
        error=error,
        entries=entries,
    )


def _json(payload: object) -> str:
    """Return stable, UTF-8-friendly JSON for an MCP resource."""
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False)


def _diagnosis_payload(report: DiagnosisReport) -> DiagnosisPayload:
    """Convert a diagnosis report to a metadata-only MCP payload."""
    home = report.layout.home
    status = report.status
    counts = CountsPayload(
        findings=len(report.findings),
        fixable=len(report.fixable),
        manual=len(report.manual),
        warnings=_count_severity(report.findings, WARNING),
        errors=_count_severity(report.findings, ERROR),
        info=_count_severity(report.findings, INFO),
    )
    return DiagnosisPayload(
        home=display_path(home, home),
        exit_code=report.exit_code,
        counts=counts,
        status=StatusPayload(
            installation=status.installation,
            zshrc=status.zshrc,
            zshrc_detail=status.zshrc_detail,
            exports=status.exports,
            owner_only_exports=status.owner_only_exports,
            shlibs=status.shlibs,
            original_exists=status.original_exists,
            unsorted_exists=status.unsorted_exists,
            backups=status.backups,
        ),
        findings=[_finding_payload(finding, home) for finding in report.findings],
    )


def _finding_payload(finding: Finding, home: Path) -> FindingPayload:
    """Return a metadata-only finding payload."""
    return FindingPayload(
        code=finding.code,
        severity=finding.severity,
        summary=finding.summary,
        path=display_path(finding.path, home) if finding.path is not None else None,
        line=finding.line,
        fixable=finding.fixable,
        detail=finding.detail,
        hint=finding.hint,
    )


def _count_severity(findings: tuple[Finding, ...], severity: str) -> int:
    """Return the number of findings with one severity."""
    return sum(1 for finding in findings if finding.severity == severity)
