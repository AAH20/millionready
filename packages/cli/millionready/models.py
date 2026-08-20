from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

Severity = Literal["critical", "high", "medium", "low"]
Status = Literal["pass", "fail", "unknown"]


@dataclass(frozen=True)
class Objective:
    requests_per_day: int = 1_000_000
    availability_percent: float = 99.9
    p99_latency_ms: int = 500
    maximum_monthly_cost_usd: int | None = None
    recovery_time_minutes: int = 60
    recovery_point_minutes: int = 15

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> "Objective":
        allowed = {field.name for field in cls.__dataclass_fields__.values()}
        return cls(**{key: value[key] for key in allowed if key in value})


@dataclass(frozen=True)
class Evidence:
    path: str
    line: int | None
    message: str


@dataclass(frozen=True)
class Finding:
    rule_id: str
    title: str
    family: str
    severity: Severity
    status: Status
    summary: str
    why_it_matters: str
    remediation: str
    verification: str
    rollback: str
    evidence: tuple[Evidence, ...] = ()
    confidence: Literal["high", "medium", "low"] = "medium"

    @property
    def passed(self) -> bool:
        return self.status == "pass"


@dataclass
class RepositoryFacts:
    root: Path
    files: list[Path] = field(default_factory=list)
    text: dict[Path, str] = field(default_factory=dict)
    languages: set[str] = field(default_factory=set)
    frameworks: set[str] = field(default_factory=set)
    infrastructure: set[str] = field(default_factory=set)

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()


@dataclass(frozen=True)
class Report:
    repository: str
    objective: Objective
    score: int
    grade: str
    findings: tuple[Finding, ...]
    languages: tuple[str, ...]
    frameworks: tuple[str, ...]
    infrastructure: tuple[str, ...]
    analyzed_files: int

    @property
    def blockers(self) -> tuple[Finding, ...]:
        return tuple(
            finding
            for finding in self.findings
            if finding.status == "fail" and finding.severity in {"critical", "high"}
        )

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
