from __future__ import annotations

import json
from pathlib import Path

from .models import Span, Trace


def load_traces(path: Path) -> tuple[Trace, ...]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    spans = tuple(_iter_spans(payload))
    grouped: dict[str, list[Span]] = {}
    for span in spans:
        grouped.setdefault(span.trace_id, []).append(span)
    return tuple(
        Trace(trace_id, tuple(sorted(items, key=lambda item: (item.start_ns, item.span_id))))
        for trace_id, items in sorted(grouped.items())
    )


def _iter_spans(payload: object):
    if not isinstance(payload, dict):
        raise ValueError("OTLP JSON root must be an object")
    resource_spans = payload.get("resourceSpans")
    if not isinstance(resource_spans, list):
        raise ValueError("OTLP JSON must contain resourceSpans")
    for resource in resource_spans:
        if not isinstance(resource, dict):
            continue
        resource_attributes = _attributes(
            resource.get("resource", {}).get("attributes", [])
            if isinstance(resource.get("resource"), dict)
            else []
        )
        scopes = resource.get("scopeSpans", resource.get("instrumentationLibrarySpans", []))
        if not isinstance(scopes, list):
            continue
        for scope in scopes:
            if not isinstance(scope, dict) or not isinstance(scope.get("spans"), list):
                continue
            for raw in scope["spans"]:
                if isinstance(raw, dict):
                    yield _span(raw, resource_attributes)


def _span(raw: dict[str, object], resource_attributes: dict[str, object]) -> Span:
    attributes = resource_attributes | _attributes(raw.get("attributes", []))
    status_value = raw.get("status")
    status = "UNSET"
    if isinstance(status_value, dict):
        status = str(status_value.get("code", "UNSET"))
    return Span(
        trace_id=str(raw["traceId"]),
        span_id=str(raw["spanId"]),
        parent_span_id=str(raw["parentSpanId"]) if raw.get("parentSpanId") else None,
        name=str(raw["name"]),
        kind=str(raw.get("kind", "SPAN_KIND_UNSPECIFIED")),
        start_ns=int(raw.get("startTimeUnixNano", 0)),
        end_ns=int(raw.get("endTimeUnixNano", 0)),
        attributes=attributes,
        status=status,
    )


def _attributes(raw: object) -> dict[str, object]:
    if not isinstance(raw, list):
        return {}
    result: dict[str, object] = {}
    for item in raw:
        if not isinstance(item, dict) or "key" not in item:
            continue
        value = item.get("value")
        result[str(item["key"])] = _any_value(value)
    return result


def _any_value(value: object) -> object:
    if not isinstance(value, dict):
        return value
    for key in (
        "stringValue",
        "boolValue",
        "intValue",
        "doubleValue",
        "bytesValue",
    ):
        if key in value:
            return value[key]
    if "arrayValue" in value and isinstance(value["arrayValue"], dict):
        return [_any_value(item) for item in value["arrayValue"].get("values", [])]
    return value
