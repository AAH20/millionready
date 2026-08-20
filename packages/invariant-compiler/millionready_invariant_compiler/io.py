from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .models import Constitution, VerificationReport


def load_constitution(path: Path) -> Constitution:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("constitution root must be an object")
    return Constitution.from_dict(value)


def write_constitution(path: Path, constitution: Constitution) -> None:
    _write_json(path, constitution.to_dict())


def accept(
    constitution: Constitution,
    invariant_ids: set[str] | None = None,
) -> Constitution:
    selected = invariant_ids or {item.invariant_id for item in constitution.invariants}
    unknown = selected - {item.invariant_id for item in constitution.invariants}
    if unknown:
        raise ValueError(f"unknown invariant ids: {', '.join(sorted(unknown))}")
    return replace(
        constitution,
        invariants=tuple(
            replace(item, status="accepted") if item.invariant_id in selected else item
            for item in constitution.invariants
        ),
    )


def write_verification(path: Path, report: VerificationReport) -> None:
    _write_json(path, report.to_dict())


def write_changeproof_contract(
    path: Path,
    constitution_path: str,
    traces_path: str,
) -> None:
    payload = {
        "proofs": [
            {
                "proof_id": "CP-INVARIANT-CONSTITUTION",
                "title": "Accepted production constitution remains valid",
                "invariant": "MRI-CONSTITUTION",
                "command": [
                    "python3",
                    "-m",
                    "millionready_invariant_compiler",
                    "verify",
                    "--constitution",
                    constitution_path,
                    "--traces",
                    traces_path,
                ],
                "timeout_seconds": 60,
                "why_it_matters": "The proposed change must preserve explicitly accepted production behavior contracts.",
            }
        ]
    }
    _write_json(path, payload)


def verification_markdown(report: VerificationReport) -> str:
    verdict = "PASS" if report.passed else "FAIL"
    lines = [
        "# MillionReady Constitution Verification",
        "",
        f"**Verdict:** {verdict}",
        "",
        f"- Traces checked: {report.checked_traces}",
        f"- Accepted invariants checked: {report.checked_invariants}",
        f"- Violations: {len(report.violations)}",
        "",
    ]
    if report.violations:
        lines.extend(["## Violations", ""])
        for violation in report.violations:
            lines.extend(
                [
                    f"### `{violation.invariant_id}` on `{violation.operation_id or violation.trace_id}`",
                    "",
                    violation.message,
                    "",
                    "```json",
                    json.dumps(violation.evidence, indent=2),
                    "```",
                    "",
                ]
            )
    return "\n".join(lines)


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
