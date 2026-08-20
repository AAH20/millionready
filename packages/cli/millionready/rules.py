from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from .models import Evidence, Finding, Objective, RepositoryFacts

Rule = Callable[[RepositoryFacts, Objective], Finding]


def _matches(facts: RepositoryFacts, pattern: str, limit: int = 3) -> tuple[Evidence, ...]:
    regex = re.compile(pattern, re.IGNORECASE)
    evidence: list[Evidence] = []
    for path, content in facts.text.items():
        for line_number, line in enumerate(content.splitlines(), start=1):
            if regex.search(line):
                evidence.append(
                    Evidence(facts.relative(path), line_number, line.strip()[:180])
                )
                if len(evidence) >= limit:
                    return tuple(evidence)
    return tuple(evidence)


def _files(facts: RepositoryFacts, predicate: Callable[[Path], bool], limit: int = 3) -> tuple[Evidence, ...]:
    return tuple(
        Evidence(facts.relative(path), None, "Relevant configuration discovered")
        for path in facts.files
        if predicate(path)
    )[:limit]


def _finding(
    *,
    rule_id: str,
    title: str,
    family: str,
    severity: str,
    present: bool,
    summary_pass: str,
    summary_fail: str,
    why: str,
    remediation: str,
    verification: str,
    rollback: str,
    evidence: tuple[Evidence, ...],
    confidence: str = "medium",
) -> Finding:
    return Finding(
        rule_id=rule_id,
        title=title,
        family=family,
        severity=severity,  # type: ignore[arg-type]
        status="pass" if present else "fail",
        summary=summary_pass if present else summary_fail,
        why_it_matters=why,
        remediation=remediation,
        verification=verification,
        rollback=rollback,
        evidence=evidence,
        confidence=confidence,  # type: ignore[arg-type]
    )


def ci_pipeline(facts: RepositoryFacts, _: Objective) -> Finding:
    evidence = _files(
        facts,
        lambda path: ".github/workflows/" in facts.relative(path)
        or path.name in {"Jenkinsfile", ".gitlab-ci.yml"},
    )
    return _finding(
        rule_id="MR-DEPLOY-001",
        title="Automated delivery checks",
        family="deployment",
        severity="high",
        present=bool(evidence),
        summary_pass="A CI pipeline is present.",
        summary_fail="No supported CI pipeline was found.",
        why="Unrepeatable builds make every reliability or security fix dependent on manual discipline.",
        remediation="Add CI that installs from a lockfile and runs tests, linting, security checks, and build verification.",
        verification="Break one test intentionally and prove the pipeline rejects the change.",
        rollback="Remove the workflow or revert the required status check if it blocks emergency delivery.",
        evidence=evidence,
        confidence="high",
    )


def health_contract(facts: RepositoryFacts, _: Objective) -> Finding:
    evidence = _matches(facts, r"(/healthz?|/readyz?|livenessProbe|readinessProbe|healthcheck)")
    return _finding(
        rule_id="MR-REL-001",
        title="Machine-verifiable health contract",
        family="reliability",
        severity="high",
        present=bool(evidence),
        summary_pass="Health or readiness behavior is represented in code or deployment configuration.",
        summary_fail="No health, liveness, or readiness contract was found.",
        why="Load balancers and orchestrators cannot distinguish a running process from a service ready to receive traffic.",
        remediation="Implement separate liveness and readiness checks; readiness must include only dependencies required to serve traffic.",
        verification="Make a required dependency unavailable and prove readiness fails while liveness remains stable.",
        rollback="Restore the previous probe configuration and route traffic using the last known-good health endpoint.",
        evidence=evidence,
    )


def outbound_timeouts(facts: RepositoryFacts, _: Objective) -> Finding:
    clients = _matches(facts, r"\b(requests\.(get|post|put|delete)|httpx\.|fetch\(|axios\.|http\.client|grpc\.)")
    timeouts = _matches(facts, r"\b(timeout|deadline|AbortSignal\.timeout|context\.WithTimeout)\b")
    present = not clients or bool(timeouts)
    evidence = timeouts if timeouts else clients
    return _finding(
        rule_id="MR-TRAFFIC-001",
        title="Bounded outbound calls",
        family="traffic",
        severity="critical",
        present=present,
        summary_pass="Outbound calls are absent or timeout/deadline handling is represented.",
        summary_fail="Outbound network calls were found without visible timeout or deadline handling.",
        why="An unbounded dependency call can exhaust workers and connections, turning one slow dependency into total service failure.",
        remediation="Define connect and response deadlines at the shared client boundary and propagate cancellation through request handling.",
        verification="Inject a dependency that never responds and prove concurrency, memory, and latency remain bounded.",
        rollback="Revert the client wrapper while retaining dependency-level monitoring and reduced concurrency.",
        evidence=evidence,
    )


def retry_safety(facts: RepositoryFacts, _: Objective) -> Finding:
    retries = _matches(
        facts,
        r"\b(retry|retries|backoff|tenacity|Retry-After)\b|"
        r"for\s+\w*(attempt|try)\w*\s+in\s+range\(\s*[2-9]|"
        r"sleep\(\s*2\s*\*\*",
    )
    idempotency = _matches(
        facts,
        r"\b(idempoten\w*|dedup\w*|request[_-]?id|operation[_-]?id)\b",
    )
    present = not retries or bool(idempotency)
    return _finding(
        rule_id="MR-STATE-001",
        title="Retry-safe side effects",
        family="state",
        severity="critical",
        present=present,
        summary_pass="Retries are absent or paired with visible idempotency/deduplication semantics.",
        summary_fail="Retry behavior exists without visible idempotency or deduplication semantics.",
        why="Retries can duplicate orders, payments, notifications, and state transitions during the failures they are intended to survive.",
        remediation="Add an idempotency key at the operation boundary and persist the result atomically with the side effect where possible.",
        verification="Drop the response after committing the operation, retry it repeatedly, and prove only one externally visible effect occurs.",
        rollback="Disable automatic retries for mutating operations until the idempotency boundary is restored.",
        evidence=idempotency or retries,
    )


def database_pooling(facts: RepositoryFacts, _: Objective) -> Finding:
    database = _matches(facts, r"\b(postgres|psycopg|sqlalchemy|prisma|sequelize|typeorm|jdbc|mongodb)\b")
    pool = _matches(facts, r"\b(pool_size|poolsize|connectionpool|pool_timeout|max_connections|pgbouncer)\b")
    present = not database or bool(pool)
    return _finding(
        rule_id="MR-DATA-001",
        title="Bounded database connections",
        family="state",
        severity="high",
        present=present,
        summary_pass="Database use is absent or explicit connection-pool bounds were found.",
        summary_fail="Database use was found without explicit connection-pool bounds.",
        why="Unbounded or per-request connections commonly make the database the first hard concurrency ceiling.",
        remediation="Configure a bounded pool from the database connection budget and deployment replica count; define acquisition timeouts.",
        verification="Load test beyond the expected concurrency and prove database connections never exceed the allocated budget.",
        rollback="Restore the previous pool size and reduce replica concurrency if acquisition failures exceed the error budget.",
        evidence=pool or database,
    )


def database_migrations(facts: RepositoryFacts, _: Objective) -> Finding:
    database = _matches(facts, r"\b(postgres|psycopg|sqlalchemy|prisma|sequelize|typeorm|jdbc|mongodb)\b")
    migrations = _files(
        facts,
        lambda path: "migration" in facts.relative(path).lower()
        or path.name in {"alembic.ini", "schema.prisma"},
    )
    present = not database or bool(migrations)
    return _finding(
        rule_id="MR-DATA-002",
        title="Versioned database evolution",
        family="state",
        severity="high",
        present=present,
        summary_pass="Database use is absent or migration artifacts are versioned with the repository.",
        summary_fail="Database use was found without a supported migration artifact.",
        why="Unversioned schema changes prevent reproducible deployment and safe rollback across application versions.",
        remediation="Adopt a migration tool and use expand/migrate/contract changes compatible with both old and new application versions.",
        verification="Deploy old and new application versions concurrently against the expanded schema, then test rollback.",
        rollback="Keep additive schema changes in place while rolling application code back; contract only after the compatibility window.",
        evidence=migrations or database,
    )


def observability(facts: RepositoryFacts, objective: Objective) -> Finding:
    evidence = _matches(facts, r"\b(opentelemetry|prometheus|statsd|meterprovider|tracerprovider|sentry_sdk|sentry\.init)\b")
    return _finding(
        rule_id="MR-OBS-001",
        title="SLO-capable telemetry",
        family="observability",
        severity="high",
        present=bool(evidence),
        summary_pass="Metrics or tracing instrumentation was found.",
        summary_fail=f"No supported metrics or tracing instrumentation was found for the {objective.availability_percent}% availability target.",
        why="A reliability objective without request, error, and latency measurements cannot be enforced or operated.",
        remediation="Instrument request rate, errors, duration, dependency calls, and saturation with OpenTelemetry or an equivalent standard.",
        verification="Generate known successful and failed traffic and reconcile emitted SLIs with the load generator totals.",
        rollback="Disable the exporter while retaining local instrumentation if telemetry causes unacceptable overhead.",
        evidence=evidence,
    )


def secret_hygiene(facts: RepositoryFacts, _: Objective) -> Finding:
    evidence = _matches(
        facts,
        r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*[\"'][A-Za-z0-9_\-/+=]{16,}[\"']",
    )
    return _finding(
        rule_id="MR-SEC-001",
        title="No obvious committed credentials",
        family="security",
        severity="critical",
        present=not evidence,
        summary_pass="No obvious high-entropy credential assignments were found.",
        summary_fail="Potential committed credentials were found and require human validation.",
        why="A repository credential can be harvested from history even after the current file is corrected.",
        remediation="Validate and revoke exposed values, purge history where appropriate, and replace them with workload identity or a secrets manager.",
        verification="Run provider-side credential inventory and repository secret scanning, then prove the revoked value is unusable.",
        rollback="Credential rotation is intentionally irreversible; roll back application configuration only to another valid managed secret.",
        evidence=evidence,
        confidence="low",
    )


def container_hardening(facts: RepositoryFacts, _: Objective) -> Finding:
    dockerfiles = [path for path in facts.files if path.name == "Dockerfile"]
    if not dockerfiles:
        return _finding(
            rule_id="MR-DEPLOY-002",
            title="Least-privilege container runtime",
            family="deployment",
            severity="medium",
            present=True,
            summary_pass="No Dockerfile is present, so this invariant is not applicable.",
            summary_fail="",
            why="Containers running as root increase the consequence of an application compromise.",
            remediation="Run the application as a dedicated non-root user.",
            verification="Start the built image and assert the process UID is neither root nor zero.",
            rollback="Restore the prior runtime user temporarily if required files cannot be accessed, then correct ownership.",
            evidence=(),
        )
    evidence = _matches(facts, r"^\s*USER\s+(?!root\b|0\b).+", limit=3)
    return _finding(
        rule_id="MR-DEPLOY-002",
        title="Least-privilege container runtime",
        family="deployment",
        severity="medium",
        present=bool(evidence),
        summary_pass="A non-root Docker runtime user was found.",
        summary_fail="A Dockerfile exists without a visible non-root USER directive.",
        why="Containers running as root increase the consequence of an application compromise.",
        remediation="Create a dedicated runtime user, copy files with correct ownership, and set USER in the final stage.",
        verification="Start the built image and assert the process UID is neither root nor zero.",
        rollback="Restore the prior runtime user temporarily if required files cannot be accessed, then correct ownership.",
        evidence=evidence or _files(facts, lambda path: path.name == "Dockerfile"),
    )


def recovery_proof(facts: RepositoryFacts, objective: Objective) -> Finding:
    evidence = _matches(facts, r"\b(restore test|restore_test|disaster recovery|recovery runbook|backup verification|rto|rpo)\b")
    return _finding(
        rule_id="MR-RECOVERY-001",
        title="Tested recovery objective",
        family="reliability",
        severity="high",
        present=bool(evidence),
        summary_pass="Recovery testing or explicit recovery objectives were found.",
        summary_fail=f"No recovery proof was found for RTO {objective.recovery_time_minutes}m / RPO {objective.recovery_point_minutes}m.",
        why="A backup is only an assumption until restoration is exercised within the declared recovery objectives.",
        remediation="Automate restoration into an isolated environment, validate integrity, and record achieved RTO and RPO.",
        verification="Delete the disposable environment, restore from the documented backup path, and measure recovery end to end.",
        rollback="Recovery tests should use isolated resources; destroy the test environment without modifying production backups.",
        evidence=evidence,
    )


RULES: tuple[Rule, ...] = (
    ci_pipeline,
    health_contract,
    outbound_timeouts,
    retry_safety,
    database_pooling,
    database_migrations,
    observability,
    secret_hygiene,
    container_hardening,
    recovery_proof,
)
