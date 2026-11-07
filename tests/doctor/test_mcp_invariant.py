"""MCP metadata invariant.

MCP tools and resources may expose paths, line numbers, names, kinds, counts
and modes. They must never expose file contents, values, diffs or masked
snippets. ``Finding`` has no value field, and Gitleaks is no security boundary.
"""

from __future__ import annotations

import pytest
from mcp import Client

from lion.doctor import collect_diagnosis
from lion.doctor.render import render_report
from lion.server import mcp
from lion.shlib.layout import ShlibLayout

TOKEN = "ghp_aB3dE5fG7hI9jK1lM3nO5pQ7rS9tU1vW"


@pytest.fixture
def anyio_backend() -> str:
    """Run async tests on asyncio."""
    return "asyncio"


def test_diagnosis_never_contains_the_secret_value(installed: ShlibLayout) -> None:
    """The reusable diagnosis core stays metadata-only."""
    path = installed.exports / "GITHUB_TOKEN"
    path.write_text(TOKEN + "\n", encoding="utf-8")
    path.chmod(0o600)

    report = collect_diagnosis(installed)
    findings = [finding for finding in report.findings if finding.code == "exports.possible_secret"]

    assert findings
    assert TOKEN not in repr(report)
    assert TOKEN not in repr(report.findings)
    assert TOKEN not in repr(findings[0])
    assert TOKEN not in "\n".join(render_report(report, color=False))


@pytest.mark.anyio
async def test_mcp_diagnose_never_contains_the_secret_value(
    installed: ShlibLayout,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The MCP diagnose tool exposes metadata only, in every serialization."""
    path = installed.exports / "GITHUB_TOKEN"
    path.write_text(TOKEN + "\n", encoding="utf-8")
    path.chmod(0o644)
    monkeypatch.setenv("HOME", str(installed.home))

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool("diagnose", {})

    assert not result.is_error
    assert result.structured_content is not None
    assert "exports.possible_secret" in repr(result.structured_content)
    assert TOKEN not in repr(result.structured_content)
    assert TOKEN not in repr(result.content)
    assert TOKEN not in repr(result)
