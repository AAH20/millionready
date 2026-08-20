from __future__ import annotations

from pathlib import Path

from .models import Objective, Report
from .rules import RULES
from .scanner import scan_repository

WEIGHTS = {"critical": 13, "high": 8, "medium": 5, "low": 2}


def analyze(root: Path, objective: Objective | None = None) -> Report:
    objective = objective or Objective()
    facts = scan_repository(root)
    findings = tuple(rule(facts, objective) for rule in RULES)
    available = sum(WEIGHTS[finding.severity] for finding in findings)
    earned = sum(WEIGHTS[finding.severity] for finding in findings if finding.passed)
    score = round(100 * earned / available) if available else 0
    return Report(
        repository=facts.root.name,
        objective=objective,
        score=score,
        grade=_grade(score),
        findings=findings,
        languages=tuple(sorted(facts.languages)),
        frameworks=tuple(sorted(facts.frameworks)),
        infrastructure=tuple(sorted(facts.infrastructure)),
        analyzed_files=len(facts.files),
    )


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"
