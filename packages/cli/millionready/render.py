from __future__ import annotations

import json
from pathlib import Path

from .models import Finding, Report

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def markdown(report: Report) -> str:
    objective = report.objective
    lines = [
        "# MillionReady Production Proof",
        "",
        f"**Repository:** `{report.repository}`  ",
        f"**Readiness:** **{report.score}/100 ({report.grade})**  ",
        f"**Target:** {objective.requests_per_day:,} requests/day, "
        f"{objective.availability_percent}% availability, p99 <= {objective.p99_latency_ms} ms  ",
        f"**Analyzed:** {report.analyzed_files} text/configuration files",
        "",
        "> Static evidence indicates readiness signals; it does not prove runtime capacity. "
        "Every blocker includes the experiment required to earn that proof.",
        "",
        "## Executive Summary",
        "",
        f"- {len(report.blockers)} critical/high blockers",
        f"- {sum(item.status == 'pass' for item in report.findings)} invariants passed",
        f"- {sum(item.status == 'fail' for item in report.findings)} invariants need evidence or remediation",
        f"- Languages: {', '.join(report.languages) or 'not detected'}",
        f"- Frameworks: {', '.join(report.frameworks) or 'not detected'}",
        f"- Infrastructure: {', '.join(report.infrastructure) or 'not detected'}",
        "",
        "## Prioritized Change Plan",
        "",
    ]
    failures = sorted(
        (finding for finding in report.findings if finding.status == "fail"),
        key=lambda item: (SEVERITY_ORDER[item.severity], item.rule_id),
    )
    if not failures:
        lines.append("No static blockers found. Proceed to workload and failure verification.")
    for index, finding in enumerate(failures, start=1):
        lines.extend(_finding_markdown(index, finding))

    lines.extend(["", "## Passed Invariants", ""])
    for finding in report.findings:
        if finding.status == "pass":
            lines.append(f"- [x] `{finding.rule_id}` {finding.title}")
    lines.extend(
        [
            "",
            "---",
            "Generated deterministically by [MillionReady](https://github.com/AAH20/millionready).",
            "",
        ]
    )
    return "\n".join(lines)


def _finding_markdown(index: int, finding: Finding) -> list[str]:
    lines = [
        f"### {index}. [{finding.severity.upper()}] {finding.title}",
        "",
        f"`{finding.rule_id}` · {finding.family} · confidence: {finding.confidence}",
        "",
        finding.summary,
        "",
        f"**Why it matters:** {finding.why_it_matters}",
        "",
        f"**Smallest complete change:** {finding.remediation}",
        "",
        f"**Proof required:** {finding.verification}",
        "",
        f"**Rollback:** {finding.rollback}",
    ]
    if finding.evidence:
        lines.extend(["", "**Evidence:**"])
        for evidence in finding.evidence:
            location = evidence.path + (f":{evidence.line}" if evidence.line else "")
            lines.append(f"- `{location}`: {evidence.message}")
    lines.append("")
    return lines


def json_report(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2) + "\n"


def sarif(report: Report) -> str:
    failed = [finding for finding in report.findings if finding.status == "fail"]
    rules = [
        {
            "id": finding.rule_id,
            "name": finding.title.replace(" ", ""),
            "shortDescription": {"text": finding.title},
            "fullDescription": {"text": finding.why_it_matters},
            "help": {"text": finding.remediation},
            "properties": {"tags": ["production-readiness", finding.family]},
        }
        for finding in failed
    ]
    results = [_sarif_result(finding) for finding in failed]
    payload = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "MillionReady",
                        "informationUri": "https://github.com/AAH20/millionready",
                        "version": "0.1.0",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(payload, indent=2) + "\n"


def _sarif_result(finding: Finding) -> dict[str, object]:
    level = {"critical": "error", "high": "error", "medium": "warning", "low": "note"}[finding.severity]
    result: dict[str, object] = {
        "ruleId": finding.rule_id,
        "level": level,
        "message": {"text": f"{finding.summary} {finding.remediation}"},
    }
    if finding.evidence:
        first = finding.evidence[0]
        region = {"startLine": first.line} if first.line else None
        location: dict[str, object] = {
            "physicalLocation": {"artifactLocation": {"uri": first.path}}
        }
        if region:
            location["physicalLocation"]["region"] = region  # type: ignore[index]
        result["locations"] = [location]
    return result


def badge(report: Report) -> str:
    color = "brightgreen" if report.score >= 90 else "yellow" if report.score >= 70 else "orange" if report.score >= 50 else "red"
    return (
        "https://img.shields.io/badge/"
        f"MillionReady-{report.score}%2F100-{color}?logo=githubactions"
    )


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
