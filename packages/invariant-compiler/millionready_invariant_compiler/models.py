from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class Span:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    name: str
    kind: str
    start_ns: int
    end_ns: int
    attributes: dict[str, object]
    status: str = "UNSET"

    @property
    def duration_ms(self) -> float:
        return (self.end_ns - self.start_ns) / 1_000_000


@dataclass(frozen=True)
class Trace:
    trace_id: str
    spans: tuple[Span, ...]

    def operation_id(self, correlation_key: str) -> str | None:
        for span in self.spans:
            value = span.attributes.get(correlation_key)
            if value is not None:
                return str(value)
        return None


InvariantType = Literal["cardinality", "ordering", "topology", "latency"]
InvariantStatus = Literal["proposed", "accepted", "rejected"]


@dataclass(frozen=True)
class Invariant:
    invariant_id: str
    invariant_type: InvariantType
    description: str
    parameters: dict[str, object]
    support: float
    samples: int
    status: InvariantStatus = "proposed"


@dataclass(frozen=True)
class Constitution:
    schema_version: str
    correlation_key: str
    source_traces: int
    minimum_support: float
    invariants: tuple[Invariant, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> "Constitution":
        raw_invariants = value.get("invariants")
        if not isinstance(raw_invariants, list):
            raise ValueError("constitution invariants must be an array")
        invariants = tuple(
            Invariant(
                invariant_id=str(item["invariant_id"]),
                invariant_type=str(item["invariant_type"]),  # type: ignore[arg-type]
                description=str(item["description"]),
                parameters=dict(item["parameters"]),
                support=float(item["support"]),
                samples=int(item["samples"]),
                status=str(item.get("status", "proposed")),  # type: ignore[arg-type]
            )
            for item in raw_invariants
            if isinstance(item, dict)
        )
        return cls(
            schema_version=str(value.get("schema_version", "1.0")),
            correlation_key=str(value["correlation_key"]),
            source_traces=int(value["source_traces"]),
            minimum_support=float(value["minimum_support"]),
            invariants=invariants,
        )


@dataclass(frozen=True)
class Violation:
    invariant_id: str
    trace_id: str
    operation_id: str | None
    message: str
    evidence: dict[str, object]


@dataclass(frozen=True)
class VerificationReport:
    checked_traces: int
    checked_invariants: int
    violations: tuple[Violation, ...]

    @property
    def passed(self) -> bool:
        return not self.violations

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"passed": self.passed}
