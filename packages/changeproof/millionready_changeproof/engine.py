from __future__ import annotations

from pathlib import Path

from millionready import analyze

from .models import ChangeReport, ProofContract, ProofResult, StaticRegression
from .runner import execute


def compare(base: Path, head: Path, contracts: tuple[ProofContract, ...]) -> ChangeReport:
    base = base.resolve()
    head = head.resolve()
    base_report = analyze(base)
    head_report = analyze(head)
    base_status = {finding.rule_id: finding.status for finding in base_report.findings}
    static_regressions = tuple(
        StaticRegression(
            rule_id=finding.rule_id,
            title=finding.title,
            severity=finding.severity,
            summary=finding.summary,
        )
        for finding in head_report.findings
        if finding.status == "fail" and base_status.get(finding.rule_id) == "pass"
    )
    proofs = tuple(_run_contract(contract, base, head) for contract in contracts)
    return ChangeReport(
        base_repository=base.name,
        head_repository=head.name,
        base_score=base_report.score,
        head_score=head_report.score,
        static_regressions=static_regressions,
        proofs=proofs,
    )


def _run_contract(contract: ProofContract, base: Path, head: Path) -> ProofResult:
    base_execution = execute(contract, base, "base")
    head_execution = execute(contract, head, "head")
    if base_execution.passed and not head_execution.passed:
        classification = "regression"
    elif not base_execution.passed and head_execution.passed:
        classification = "fixed"
    elif base_execution.passed and head_execution.passed:
        classification = "stable-pass"
    else:
        classification = "stable-fail"
    return ProofResult(
        contract=contract,
        base=base_execution,
        head=head_execution,
        classification=classification,  # type: ignore[arg-type]
    )
