from __future__ import annotations

import json

from .models import ChangeReport, Execution


def markdown(report: ChangeReport) -> str:
    verdict = "PASS" if report.merge_allowed else "BLOCKED"
    lines = [
        "# MillionReady ChangeProof",
        "",
        f"## Merge verdict: **{verdict}**",
        "",
        f"- Static readiness: `{report.base_score}/100` -> `{report.head_score}/100`",
        f"- Static regressions: {len(report.static_regressions)}",
        f"- Executable regressions: {len(report.executable_regressions)}",
        "",
    ]
    if report.static_regressions:
        lines.extend(["## Changed Static Invariants", ""])
        for regression in report.static_regressions:
            lines.append(
                f"- **[{regression.severity.upper()}] {regression.title}** "
                f"(`{regression.rule_id}`): {regression.summary}"
            )
        lines.append("")

    lines.extend(["## Executable Proofs", ""])
    for result in report.proofs:
        symbol = "FAIL" if result.blocks_merge else "PASS"
        lines.extend(
            [
                f"### [{symbol}] {result.contract.title}",
                "",
                f"`{result.contract.proof_id}` · invariant `{result.contract.invariant}` · "
                f"classification `{result.classification}`",
                "",
                result.contract.why_it_matters,
                "",
                f"- Base: {'passed' if result.base.passed else 'failed'} in {result.base.duration_ms} ms",
                f"- Head: {'passed' if result.head.passed else 'failed'} in {result.head.duration_ms} ms",
            ]
        )
        if result.blocks_merge:
            lines.extend(["", "**Minimal counterexample:**", "", "```text"])
            lines.append(_counterexample(result.head))
            lines.extend(["```", ""])
    lines.extend(
        [
            "---",
            "A static warning never blocks by itself. The merge gate is controlled by executable proof regressions.",
        ]
    )
    return "\n".join(lines) + "\n"


def json_report(report: ChangeReport) -> str:
    return json.dumps(report.to_dict(), indent=2) + "\n"


def _counterexample(execution: Execution) -> str:
    if execution.timed_out:
        return "Experiment exceeded its bounded execution deadline."
    output = (execution.stdout + "\n" + execution.stderr).strip()
    return output or f"Experiment exited with code {execution.exit_code}."
