# MillionReady

**A production proof for the app you built fast.**

MillionReady converts a repository and an explicit operating target into an
evidence-backed readiness report. It finds the next reliability, state,
deployment, security, and observability boundaries; then specifies the smallest
complete remediation, the experiment that proves it, and the rollback path.

It does not claim that static analysis proves scale. It tells reviewers which
runtime proofs are still missing.

## Try It Locally

No account, API key, or source upload is required.

```bash
python -m pip install -e packages/cli
millionready init ../your-app
millionready scan ../your-app --fail-on none
```

Outputs are written to `../your-app/.millionready/`:

- `production-proof.md`: shareable engineering report and change plan
- `report.json`: automation-friendly result
- `results.sarif`: GitHub code-scanning compatible findings
- `badge.txt`: generated readiness badge URL

## Define The Target

`millionready init` creates a reviewable `millionready.json`:

```json
{
  "requests_per_day": 1000000,
  "availability_percent": 99.9,
  "p99_latency_ms": 500,
  "maximum_monthly_cost_usd": 10000,
  "recovery_time_minutes": 60,
  "recovery_point_minutes": 15
}
```

The objective prevents vague claims such as "production ready." A repository
is assessed against a declared workload and recovery contract.

## Run It In GitHub

Copy `.github/workflows/millionready.yml` into a repository or use the included
composite action:

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: AAH20/millionready@v1
    with:
      fail-on: critical
```

The action publishes the full report to the workflow summary and preserves the
JSON, Markdown, and SARIF artifacts for review.

## Current Invariants

MillionReady 0.1 checks a deliberately narrow set of high-consequence signals:

| Family | Invariant |
|---|---|
| Traffic | Outbound dependency work is bounded by timeouts or deadlines |
| State | Retries do not duplicate externally visible effects |
| State | Database connection concurrency is explicitly bounded |
| State | Database evolution is versioned and rollback-compatible |
| Deployment | Changes pass an automated delivery pipeline |
| Deployment | Containers run with least privilege |
| Reliability | Orchestrators have a machine-verifiable health contract |
| Reliability | Recovery objectives have executable restoration evidence |
| Observability | The requested SLO can be calculated from emitted telemetry |
| Security | Obvious committed credentials receive immediate review |

The engine uses deterministic evidence. Language models may eventually propose
changes, but they will not decide whether an invariant passed.

## Distribution Contract

The open-source product remains useful without a hosted account:

1. Run locally against private code.
2. Commit the objective, not the generated report.
3. Review findings as ordinary engineering evidence.
4. Share a report or badge when it is useful.
5. Upgrade only when an organization needs cross-repository learning,
   runtime experiments, managed canaries, or policy enforcement.

This keeps adoption aligned with developer value rather than forcing a sales
conversation before the first result.

## Monorepo Layout

```text
packages/cli/       deterministic scanner, report engine, and tests
examples/           reproducible failure fixtures and future proof labs
.github/workflows/  product CI and dogfooding
action.yml          zero-configuration GitHub distribution surface
```

Runtime adapters, experiment runners, and hosted control-plane components can
evolve as separate packages without coupling the open CLI to a hosted service.

## Scope

MillionReady is an engineering decision aid. It is not a security certification,
capacity guarantee, or replacement for load, failure, recovery, and penetration
testing. False positives should be resolved by adding machine-verifiable evidence,
not by accepting a black-box score.

## License

Apache-2.0
