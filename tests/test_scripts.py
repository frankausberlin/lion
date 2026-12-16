"""Tests for the opt-in suite runner scripts."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _copy_runner(
    tmp_path: Path, script_name: str, *, suite_name: str, suite_kind: str
) -> subprocess.CompletedProcess[str]:
    """Run one suite script in a temporary tree with a special suite path."""
    shutil.copytree(ROOT / "scripts", tmp_path / "scripts")
    tests = tmp_path / "tests"
    tests.mkdir()
    suite = tests / suite_name
    if suite_kind == "symlink":
        target = tmp_path / "elsewhere"
        target.mkdir()
        suite.symlink_to(target, target_is_directory=True)
    elif suite_kind == "file":
        suite.write_text("not a directory\n", encoding="utf-8")
    return subprocess.run(
        ["bash", str(tmp_path / "scripts" / script_name)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("script_name", "suite_name"),
    [("test-e2e.sh", "e2e"), ("test-agent.sh", "agent")],
)
@pytest.mark.parametrize("suite_kind", ["symlink", "file"])
def test_suite_runner_rejects_unusable_suite_path(
    tmp_path: Path, script_name: str, suite_name: str, suite_kind: str
) -> None:
    """A symlink or non-directory at the suite path aborts loudly."""
    completed = _copy_runner(tmp_path, script_name, suite_name=suite_name, suite_kind=suite_kind)

    assert completed.returncode == 1
    assert "Error:" in completed.stderr
    assert "suite path" in completed.stderr or "is not a directory" in completed.stderr
