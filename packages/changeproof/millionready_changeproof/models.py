from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class ProofContract:
    proof_id: str
    title: str
    command: tuple[str, ...]
    invariant: str
    timeout_seconds: float = 30.0
    why_it_matters: str = ""

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> "ProofContract":
        command = value.get("command")
        if not isinstance(command, list) or not command or not all(isinstance(item, str) for item in command):
            raise ValueError("proof command must be a non-empty array of strings")
        return cls(
            proof_id=str(value["proof_id"]),
            title=str(value["title"]),
            command=tuple(command),
            invariant=str(value["invariant"]),
            timeout_seconds=float(value.get("timeout_seconds", 30.0)),
            why_it_matters=str(value.get("why_it_matters", "")),
        )


@dataclass(frozen=True)
class Execution:
    revision: Literal["base", "head"]
    passed: bool
    exit_code: int | None
    duration_ms: int
    stdout: str
    stderr: str
    timed_out: bool = False


@dataclass(frozen=True)
class ProofResult:
    contract: ProofContract
    base: Execution
    head: Execution
    classification: Literal["regression", "fixed", "stable-pass", "stable-fail"]

    @property
    def blocks_merge(self) -> bool:
        return self.classification == "regression"


@dataclass(frozen=True)
class StaticRegression:
    rule_id: str
    title: str
    severity: str
    summary: str


@dataclass(frozen=True)
class ChangeReport:
    base_repository: str
    head_repository: str
    base_score: int
    head_score: int
    static_regressions: tuple[StaticRegression, ...]
    proofs: tuple[ProofResult, ...]

    @property
    def merge_allowed(self) -> bool:
        return not any(result.blocks_merge for result in self.proofs)

    @property
    def executable_regressions(self) -> tuple[ProofResult, ...]:
        return tuple(result for result in self.proofs if result.blocks_merge)

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"merge_allowed": self.merge_allowed}
