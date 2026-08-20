from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from millionready_invariant_compiler.cli import main
from millionready_invariant_compiler.io import accept
from millionready_invariant_compiler.mine import mine
from millionready_invariant_compiler.models import Span, Trace
from millionready_invariant_compiler.verify import verify


def make_trace(
    trace_id: str,
    *,
    payments: int = 1,
    include_order: bool = True,
    publish_before_order: bool = False,
    payment_duration_ms: int = 20,
) -> Trace:
    operation = f"order-{trace_id}"

    def item(span_id: str, name: str, start: int, end: int, parent: str | None = "root") -> Span:
        return Span(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent,
            name=name,
            kind="CLIENT",
            start_ns=start * 1_000_000,
            end_ns=end * 1_000_000,
            attributes={"business.operation.id": operation},
        )

    spans = [item("root", "POST /checkout", 0, 100, None)]
    spans.extend(
        item(f"payment-{index}", "payment.capture", 10 + index, 10 + index + payment_duration_ms)
        for index in range(payments)
    )
    if include_order:
        spans.append(item("db", "INSERT orders", 40, 55))
    publish_start = 32 if publish_before_order else 60
    spans.append(item("publish", "messaging.publish order-created", publish_start, publish_start + 5))
    return Trace(trace_id, tuple(spans))


class InvariantCompilerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.healthy = tuple(make_trace(str(index)) for index in range(6))
        self.proposed = mine(self.healthy, "business.operation.id", minimum_support=1.0)
        self.accepted = accept(self.proposed)

    def test_mines_proposed_invariants_without_enforcing_them(self) -> None:
        self.assertTrue(self.proposed.invariants)
        self.assertTrue(all(item.status == "proposed" for item in self.proposed.invariants))
        payment = [
            item
            for item in self.proposed.invariants
            if item.invariant_type == "cardinality"
            and item.parameters.get("span_name") == "payment.capture"
        ]
        self.assertEqual(payment[0].parameters["equals"], 1)
        self.assertEqual(payment[0].support, 1.0)

    def test_accepted_constitution_passes_healthy_traces(self) -> None:
        report = verify(self.accepted, self.healthy)
        self.assertTrue(report.passed)

    def test_verification_rejects_an_empty_accepted_constitution(self) -> None:
        proposed = mine(self.healthy, "business.operation.id", minimum_support=1.0)

        with self.assertRaisesRegex(ValueError, "no accepted invariants"):
            verify(proposed, self.healthy)

    def test_detects_duplicate_missing_order_ordering_and_latency(self) -> None:
        regressed = (
            make_trace("duplicate", payments=2),
            make_trace("missing", include_order=False),
            make_trace("ordering", publish_before_order=True),
            make_trace("slow", payment_duration_ms=200),
        )
        report = verify(self.accepted, regressed)
        messages = "\n".join(item.message for item in report.violations)
        self.assertIn("payment.capture, observed 2", messages)
        self.assertIn("INSERT orders, observed 0", messages)
        self.assertIn("required order INSERT orders before messaging.publish", messages)
        self.assertIn("payment.capture exceeded", messages)

    def test_cli_lifecycle_learn_accept_verify_compile(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            traces = root / "healthy.json"
            traces.write_text(_otlp_json(self.healthy), encoding="utf-8")
            proposed = root / "proposed.json"
            accepted_path = root / "accepted.json"
            verification = root / "verification.json"
            contract = root / "changeproof.json"
            self.assertEqual(
                main(
                    [
                        "learn",
                        str(traces),
                        "--correlation",
                        "business.operation.id",
                        "--minimum-support",
                        "1.0",
                        "--output",
                        str(proposed),
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(["accept", str(proposed), "--all", "--output", str(accepted_path)]),
                0,
            )
            self.assertEqual(
                main(
                    [
                        "verify",
                        "--constitution",
                        str(accepted_path),
                        "--traces",
                        str(traces),
                        "--output",
                        str(verification),
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(
                    [
                        "compile",
                        str(accepted_path),
                        "--constitution-path",
                        "accepted.json",
                        "--traces-path",
                        "candidate.json",
                        "--output",
                        str(contract),
                    ]
                ),
                0,
            )
            compiled = json.loads(contract.read_text(encoding="utf-8"))
            self.assertEqual(compiled["proofs"][0]["invariant"], "MRI-CONSTITUTION")


def _otlp_json(traces: tuple[Trace, ...]) -> str:
    spans = []
    for trace in traces:
        for span in trace.spans:
            raw = {
                "traceId": span.trace_id,
                "spanId": span.span_id,
                "name": span.name,
                "kind": span.kind,
                "startTimeUnixNano": str(span.start_ns),
                "endTimeUnixNano": str(span.end_ns),
                "attributes": [
                    {
                        "key": key,
                        "value": {"stringValue": str(value)},
                    }
                    for key, value in span.attributes.items()
                ],
            }
            if span.parent_span_id:
                raw["parentSpanId"] = span.parent_span_id
            spans.append(raw)
    return json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]})


if __name__ == "__main__":
    unittest.main()
