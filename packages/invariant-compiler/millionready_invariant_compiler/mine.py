from __future__ import annotations

import hashlib
import math
from collections import Counter

from .models import Constitution, Invariant, Trace


def mine(
    traces: tuple[Trace, ...],
    correlation_key: str,
    minimum_support: float = 0.95,
    minimum_samples: int = 3,
) -> Constitution:
    eligible = tuple(trace for trace in traces if trace.operation_id(correlation_key) is not None)
    if len(eligible) < minimum_samples:
        raise ValueError(
            f"need at least {minimum_samples} correlated traces, found {len(eligible)}"
        )
    invariants = (
        _mine_cardinality(eligible, minimum_support)
        + _mine_topology(eligible, minimum_support)
        + _mine_ordering(eligible, minimum_support)
        + _mine_latency(eligible, minimum_support)
    )
    return Constitution(
        schema_version="1.0",
        correlation_key=correlation_key,
        source_traces=len(eligible),
        minimum_support=minimum_support,
        invariants=tuple(sorted(invariants, key=lambda item: item.invariant_id)),
    )


def _mine_cardinality(traces: tuple[Trace, ...], minimum_support: float) -> tuple[Invariant, ...]:
    names = sorted({span.name for trace in traces for span in trace.spans})
    invariants: list[Invariant] = []
    for name in names:
        counts = [sum(span.name == name for span in trace.spans) for trace in traces]
        mode, frequency = Counter(counts).most_common(1)[0]
        support = frequency / len(traces)
        if mode == 0 or support < minimum_support:
            continue
        invariants.append(
            _invariant(
                "cardinality",
                f"{name} occurs exactly {mode} time(s) per correlated operation",
                {"span_name": name, "equals": mode},
                support,
                len(traces),
            )
        )
    return tuple(invariants)


def _mine_topology(traces: tuple[Trace, ...], minimum_support: float) -> tuple[Invariant, ...]:
    edge_counts: Counter[tuple[str, str]] = Counter()
    for trace in traces:
        by_id = {span.span_id: span for span in trace.spans}
        edges = {
            (by_id[span.parent_span_id].name, span.name)
            for span in trace.spans
            if span.parent_span_id in by_id
        }
        edge_counts.update(edges)
    return tuple(
        _invariant(
            "topology",
            f"{parent} causally contains {child}",
            {"parent": parent, "child": child},
            count / len(traces),
            len(traces),
        )
        for (parent, child), count in sorted(edge_counts.items())
        if count / len(traces) >= minimum_support
    )


def _mine_ordering(traces: tuple[Trace, ...], minimum_support: float) -> tuple[Invariant, ...]:
    names = sorted({span.name for trace in traces for span in trace.spans})
    invariants: list[Invariant] = []
    for before in names:
        for after in names:
            if before == after:
                continue
            eligible = 0
            ordered = 0
            for trace in traces:
                first = [span for span in trace.spans if span.name == before]
                second = [span for span in trace.spans if span.name == after]
                if not first or not second:
                    continue
                eligible += 1
                if max(span.end_ns for span in first) <= min(span.start_ns for span in second):
                    ordered += 1
            if eligible == len(traces) and ordered / eligible >= minimum_support:
                invariants.append(
                    _invariant(
                        "ordering",
                        f"{before} completes before {after} starts",
                        {"before": before, "after": after},
                        ordered / eligible,
                        eligible,
                    )
                )
    return tuple(invariants)


def _mine_latency(
    traces: tuple[Trace, ...], minimum_support: float
) -> tuple[Invariant, ...]:
    names = sorted({span.name for trace in traces for span in trace.spans})
    invariants: list[Invariant] = []
    for name in names:
        traces_with_span = sum(
            any(span.name == name for span in trace.spans) for trace in traces
        )
        support = traces_with_span / len(traces)
        if support < minimum_support:
            continue
        durations = sorted(
            span.duration_ms for trace in traces for span in trace.spans if span.name == name
        )
        if not durations:
            continue
        p95 = durations[max(0, math.ceil(len(durations) * 0.95) - 1)]
        budget = max(1.0, round(p95 * 1.25, 3))
        invariants.append(
            _invariant(
                "latency",
                f"{name} duration remains at or below {budget} ms",
                {"span_name": name, "maximum_ms": budget},
                support,
                len(durations),
            )
        )
    return tuple(invariants)


def _invariant(
    invariant_type: str,
    description: str,
    parameters: dict[str, object],
    support: float,
    samples: int,
) -> Invariant:
    digest = hashlib.sha256(
        f"{invariant_type}:{sorted(parameters.items())}".encode()
    ).hexdigest()[:10]
    return Invariant(
        invariant_id=f"MRI-{invariant_type.upper()}-{digest}",
        invariant_type=invariant_type,  # type: ignore[arg-type]
        description=description,
        parameters=parameters,
        support=round(support, 5),
        samples=samples,
    )
