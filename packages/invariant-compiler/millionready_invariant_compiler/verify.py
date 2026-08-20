from __future__ import annotations

from .models import Constitution, Invariant, Trace, VerificationReport, Violation


def verify(constitution: Constitution, traces: tuple[Trace, ...]) -> VerificationReport:
    accepted = tuple(
        invariant for invariant in constitution.invariants if invariant.status == "accepted"
    )
    if not accepted:
        raise ValueError("constitution has no accepted invariants")
    violations: list[Violation] = []
    for trace in traces:
        operation_id = trace.operation_id(constitution.correlation_key)
        if operation_id is None:
            violations.append(
                Violation(
                    invariant_id="MRI-CORRELATION",
                    trace_id=trace.trace_id,
                    operation_id=None,
                    message=f"trace is missing correlation attribute {constitution.correlation_key}",
                    evidence={"correlation_key": constitution.correlation_key},
                )
            )
            continue
        for invariant in accepted:
            violation = _check(invariant, trace, operation_id)
            if violation:
                violations.append(violation)
    return VerificationReport(
        checked_traces=len(traces),
        checked_invariants=len(accepted),
        violations=tuple(violations),
    )


def _check(invariant: Invariant, trace: Trace, operation_id: str) -> Violation | None:
    parameters = invariant.parameters
    if invariant.invariant_type == "cardinality":
        name = str(parameters["span_name"])
        expected = int(parameters["equals"])
        actual = sum(span.name == name for span in trace.spans)
        if actual != expected:
            return _violation(
                invariant,
                trace,
                operation_id,
                f"expected {expected} occurrence(s) of {name}, observed {actual}",
                {"span_name": name, "expected": expected, "actual": actual},
            )
    elif invariant.invariant_type == "topology":
        parent = str(parameters["parent"])
        child = str(parameters["child"])
        by_id = {span.span_id: span for span in trace.spans}
        present = any(
            span.name == child
            and span.parent_span_id in by_id
            and by_id[span.parent_span_id].name == parent
            for span in trace.spans
        )
        if not present:
            return _violation(
                invariant,
                trace,
                operation_id,
                f"required causal edge {parent} -> {child} was absent",
                {"parent": parent, "child": child},
            )
    elif invariant.invariant_type == "ordering":
        before = str(parameters["before"])
        after = str(parameters["after"])
        first = [span for span in trace.spans if span.name == before]
        second = [span for span in trace.spans if span.name == after]
        ordered = (
            bool(first)
            and bool(second)
            and max(span.end_ns for span in first) <= min(span.start_ns for span in second)
        )
        if not ordered:
            return _violation(
                invariant,
                trace,
                operation_id,
                f"required order {before} before {after} did not hold",
                {
                    "before": before,
                    "after": after,
                    "before_intervals": [[span.start_ns, span.end_ns] for span in first],
                    "after_intervals": [[span.start_ns, span.end_ns] for span in second],
                },
            )
    elif invariant.invariant_type == "latency":
        name = str(parameters["span_name"])
        maximum = float(parameters["maximum_ms"])
        durations = [span.duration_ms for span in trace.spans if span.name == name]
        if durations and max(durations) > maximum:
            return _violation(
                invariant,
                trace,
                operation_id,
                f"{name} exceeded {maximum} ms budget with {max(durations):.3f} ms",
                {"span_name": name, "maximum_ms": maximum, "observed_ms": max(durations)},
            )
    return None


def _violation(
    invariant: Invariant,
    trace: Trace,
    operation_id: str,
    message: str,
    evidence: dict[str, object],
) -> Violation:
    return Violation(
        invariant_id=invariant.invariant_id,
        trace_id=trace.trace_id,
        operation_id=operation_id,
        message=message,
        evidence=evidence,
    )
