from __future__ import annotations

import argparse
import json
from pathlib import Path

MILLISECOND = 1_000_000


def span(
    trace_id: str,
    span_id: str,
    name: str,
    start_ms: int,
    end_ms: int,
    operation_id: str,
    parent: str | None = "root",
    kind: str = "SPAN_KIND_CLIENT",
) -> dict[str, object]:
    value: dict[str, object] = {
        "traceId": trace_id,
        "spanId": span_id,
        "name": name,
        "kind": kind,
        "startTimeUnixNano": str(start_ms * MILLISECOND),
        "endTimeUnixNano": str(end_ms * MILLISECOND),
        "attributes": [
            {"key": "business.operation.id", "value": {"stringValue": operation_id}}
        ],
        "status": {"code": "STATUS_CODE_OK"},
    }
    if parent:
        value["parentSpanId"] = parent
    return value


def checkout_trace(index: int, regression: str | None = None) -> list[dict[str, object]]:
    trace_id = f"trace-{index:04d}"
    operation_id = f"order-{index:04d}"
    root_end = 280 if regression == "latency" else 100 + index
    payment_end = 230 if regression == "latency" else 30
    database_start = 40
    database_end = 55
    publish_start = 60
    publish_end = 65
    if regression == "ordering":
        publish_start, publish_end = 32, 36
    spans = [
        span(
            trace_id,
            "root",
            "POST /checkout",
            0,
            root_end,
            operation_id,
            parent=None,
            kind="SPAN_KIND_SERVER",
        ),
        span(trace_id, "payment-1", "payment.capture", 10, payment_end, operation_id),
    ]
    if regression == "duplicate-payment":
        spans.append(span(trace_id, "payment-2", "payment.capture", 31, 45, operation_id))
        database_start, database_end = 50, 65
        publish_start, publish_end = 70, 75
    if regression != "missing-order":
        spans.append(
            span(trace_id, "database", "INSERT orders", database_start, database_end, operation_id)
        )
    spans.append(
        span(
            trace_id,
            "publish",
            "messaging.publish order-created",
            publish_start,
            publish_end,
            operation_id,
            kind="SPAN_KIND_PRODUCER",
        )
    )
    return spans


def otlp(spans: list[dict[str, object]]) -> dict[str, object]:
    return {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "checkout"}}
                    ]
                },
                "scopeSpans": [
                    {"scope": {"name": "millionready.demo"}, "spans": spans}
                ],
            }
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=".invariant-demo")
    args = parser.parse_args()
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    healthy = [item for index in range(1, 7) for item in checkout_trace(index)]
    regressions = [
        item
        for index, regression in enumerate(
            ("duplicate-payment", "missing-order", "ordering", "latency"), start=101
        )
        for item in checkout_trace(index, regression)
    ]
    (output / "healthy.json").write_text(json.dumps(otlp(healthy), indent=2) + "\n")
    (output / "regressed.json").write_text(json.dumps(otlp(regressions), indent=2) + "\n")
    print(f"Generated healthy and regressed OTLP fixtures in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
