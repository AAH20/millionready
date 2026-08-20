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
  - uses: actions/checkout@v7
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
packages/changeproof/ executable base-versus-head production proofs
packages/invariant-compiler/ OTLP behavior mining and deterministic verification
examples/           reproducible failure fixtures and future proof labs
.github/workflows/  product CI and dogfooding
action.yml          zero-configuration GitHub distribution surface
```

Runtime adapters, experiment runners, and hosted control-plane components can
evolve as separate packages without coupling the open CLI to a hosted service.

## ChangeProof

ChangeProof runs the same executable production-invariant contract against a
base revision and a proposed revision. Static warnings provide context, but
only a base-pass/head-fail experiment blocks the merge.

```bash
PYTHONPATH=packages/cli:packages/changeproof python3 -m millionready_changeproof compare \
  examples/checkout-change/base \
  examples/checkout-change/head \
  --contract examples/checkout-change/changeproof.json
```

The included checkout proof simulates a payment provider committing a charge
and losing the response. The base revision reuses one idempotency key and
passes; the proposed revision changes identity on retry, creates two charges,
and is blocked with the exact counterexample.

Repositories can consume the composite Action from:

```yaml
- uses: AAH20/millionready/.github/actions/changeproof@main
  with:
    base-ref: ${{ github.event.pull_request.base.sha }}
    head-ref: ${{ github.event.pull_request.head.sha }}
    contract: changeproof.json
```

The caller must check out full Git history (`fetch-depth: 0`) before invoking
the Action. ChangeProof extracts both refs into temporary, read-only-by-convention
snapshots and never runs a proof from the mutable working tree.

## Invariant Compiler

The Invariant Compiler turns successful OTLP traces into a reviewable production
constitution. It proposes service topology, exact side-effect cardinality,
happens-before ordering, and latency budgets. Learned behavior is never enforced
automatically: an engineer must explicitly accept each proposed invariant before
verification can pass.

```bash
make invariant-demo
```

The demo learns from six healthy distributed checkout operations, accepts the
generated constitution, verifies the healthy population, and catches duplicate
payments, a missing order write, an ordering regression, and tail-latency growth.
It then compiles that constitution into a ChangeProof contract and proves the
same base-pass/head-fail regression at the merge boundary.

Use an accepted constitution in another repository with the composite Action:

```yaml
- uses: AAH20/millionready/.github/actions/invariant-compiler@main
  with:
    constitution: production/constitution.accepted.json
    traces: evidence/candidate-traces.json
```

Only normalized invariants and counterexamples need to leave the telemetry
boundary. Raw traces can remain in the customer's existing collector and CI.

## Scope

MillionReady is an engineering decision aid. It is not a security certification,
capacity guarantee, or replacement for load, failure, recovery, and penetration
testing. False positives should be resolved by adding machine-verifiable evidence,
not by accepting a black-box score.

## License

Apache-2.0
