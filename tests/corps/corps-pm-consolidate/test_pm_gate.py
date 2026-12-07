"""Tests for pm_gate.py: the Definition of Ready, freezing the package, and recording approval."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-pm-consolidate/scripts/pm_gate.py"
sys.path.insert(0, str(SCRIPT.parent))  # the script imports its vendored frontmatter.py
_SPEC = importlib.util.spec_from_file_location("corps_pm_gate", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
gate = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_pm_gate"] = gate
_SPEC.loader.exec_module(gate)

SPEC = """---
title: Saved carts
template: prd-epic
status: final
---

## Requirements
- **REQ-01 — Save:** The system shall save the cart when the user selects Save.
- **REQ-02 — Restore:** The system shall restore a saved cart on sign-in.
- **REQ-03 (OKR-1) — Measure:** The system shall record each restored cart.
"""

FLOWS = """---
title: Flows
status: confirmed
ui: true
confirmed_by: Ana
---

```mermaid
flowchart LR
  A[Cart] -->|REQ-01| B[Saved]
  B -->|REQ-02| C[Restored]
```
"""

DECISIONS = """---
title: Decisions
---

# Questions and decisions

## Q-1 — Who can save
- **Status:** answered
- **Blocks:** yes
- **Answer:** Everyone signed in.
- **Decided by:** Ana, 2026-12-06

## Q-2 — Retention
- **Status:** open
- **Blocks:** no

## Notes
- **Status:** open
"""

IMPACT = """---
title: Impact
touchpoints: [src/cart]
---

## Impact matrix

| ID | Affected feature or area | What changes | Type | Severity | Evidence | Owner | Resolution | Status |
|---|---|---|---|---|---|---|---|---|
| I-1 | Checkout | Reads saved carts | dependency | High | `src/cart/a.py:3` | Lee | Keep totals | accepted |
| I-2 | Reports | Cart counts | side effect | medium | feature-map | Kim | Note | open |
| I-3 | Search | Indexes carts | overlap | low | graph | - | - | open |
"""


def write(base: Path, rel: str, text: str) -> Path:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def feature(tmp_path: Path) -> Path:
    root = tmp_path / "saved-carts"
    write(root, "pm/spec.md", SPEC)
    write(root, "pm/flows.md", FLOWS)
    write(root, "pm/decisions.md", DECISIONS)
    write(root, "pm/product-impact.md", IMPACT)
    write(root, "pm/one-pager.md", "# Saved carts\n")
    write(root, "pm/mockups/cart.html", "<html></html>")
    return root


def run(capsys, *argv: str, code: int = 0) -> dict:
    assert gate.main(list(argv)) == code
    return json.loads(capsys.readouterr().out)


def test_ready_package(capsys, feature):
    out = run(capsys, "ready", str(feature))
    assert out["ready"] is True and out["kind"] == "feature" and out["blockers"] == []
    assert any("REQ-03" in w for w in out["warnings"])
    assert any("Q-2" in w for w in out["warnings"])


def test_questions_parser_ignores_other_sections():
    found = gate.questions(DECISIONS.split("---\n", 2)[2])
    assert [q["id"] for q in found] == ["Q-1", "Q-2"]
    assert found[0]["title"] == "Who can save" and found[0]["decided by"] == "Ana, 2026-12-06"


def test_each_blocker(capsys, feature):
    pm = feature / "pm"
    write(pm, "spec.md", SPEC.replace("status: final", "status: draft"))
    write(pm, "flows.md", FLOWS.replace("status: confirmed", "status: draft"))
    (pm / "mockups/cart.html").unlink()
    write(pm, "decisions.md", DECISIONS.replace("- **Status:** answered", "- **Status:** open"))
    write(pm, "product-impact.md", IMPACT.replace("| Lee | Keep totals | accepted |", "| Lee | Keep totals | open |"))
    (pm / "one-pager.md").unlink()
    out = run(capsys, "ready", str(feature))
    assert out["ready"] is False
    text = "\n".join(out["blockers"])
    for expected in (
        "missing one-pager.md",
        "spec.md is draft",
        "blocking question Q-1",
        "high impact I-1",
        "flows not confirmed",
        "UI change without mockups",
    ):
        assert expected in text


def test_bug_needs_reproduction(capsys, feature):
    pm = feature / "pm"
    bug = "---\ntemplate: bug-report\nstatus: final\n---\n\n## Reproduction\n- **Status:** maybe\n"
    write(pm, "spec.md", bug)
    out = run(capsys, "ready", str(feature))
    assert out["kind"] == "bug" and any("reproduction not recorded" in b for b in out["blockers"])
    write(pm, "spec.md", bug.replace("maybe", "Not reproduced"))
    assert run(capsys, "ready", str(feature))["ready"] is True


def test_request_refuses_when_not_ready(capsys, feature):
    (feature / "pm/one-pager.md").unlink()
    out = run(capsys, "request", str(feature), code=1)
    assert out["error"] == "not ready for approval"
    assert not (feature / "pm/approval-request.md").exists()


def test_request_approve_and_stale(capsys, feature):
    pm = feature / "pm"
    assert run(capsys, "status", str(feature))["state"] == "none"
    req = run(capsys, "request", str(feature))
    assert req["round"] == 1 and "mockups/cart.html" in req["files"]
    assert run(capsys, "request", str(feature))["round"] == 1  # unchanged package, same round
    assert run(capsys, "status", str(feature))["state"] == "requested"

    out = run(capsys, "record", str(feature), "--outcome", "approved", "--by", "Ana", "--note", "ship it | now")
    assert out["state"] == "approved"
    status = run(capsys, "status", str(feature))
    assert status["state"] == "approved" and status["approved_by"] == "Ana"
    assert "ship it / now" in (pm / "approval.md").read_text(encoding="utf-8")

    write(pm, "one-pager.md", "# Saved carts, edited\n")
    assert run(capsys, "status", str(feature))["state"] == "stale"


def test_approval_refused_when_package_changed_since_request(capsys, feature):
    run(capsys, "request", str(feature))
    write(feature / "pm", "flows.md", FLOWS + "\nmore\n")
    out = run(capsys, "record", str(feature), "--outcome", "approved", "--by", "Ana", code=1)
    assert "changed since it was requested" in out["error"]
    assert run(capsys, "request", str(feature))["round"] == 2


def test_changes_then_approval_keeps_the_log(capsys, feature):
    pm = feature / "pm"
    run(capsys, "request", str(feature))
    assert run(capsys, "record", str(feature), "--outcome", "changes", "--by", "Ana", "--note", "add export")[
        "state"
    ] == ("changes requested")
    assert run(capsys, "status", str(feature))["state"] == "changes requested"
    write(pm, "one-pager.md", "# Saved carts with export\n")
    assert run(capsys, "request", str(feature))["round"] == 2
    run(capsys, "record", str(feature), "--outcome", "approved", "--by", "Ana")
    text = (pm / "approval.md").read_text(encoding="utf-8")
    assert text.count("| 1 |") == 1 and text.count("| 2 |") == 1
    assert "changes requested" in text and "approved" in text


def test_record_without_request(capsys, feature):
    out = run(capsys, "record", str(feature), "--outcome", "parked", "--by", "Ana", code=1)
    assert "no approval request" in out["error"]


def test_record_needs_a_name(feature):
    assert gate.main(["record", str(feature), "--outcome", "approved", "--by", "  "]) == 1


def test_feature_without_pm_folder(tmp_path):
    assert gate.main(["ready", str(tmp_path)]) == 1
