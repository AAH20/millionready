# MillionReady Invariant Compiler

Mines conservative candidate invariants from OTLP JSON traces, requires explicit
human acceptance, verifies later traces deterministically, and emits executable
ChangeProof contracts.

```bash
invariant-compiler learn healthy.json --correlation business.operation.id
invariant-compiler accept constitution.proposed.json --all
invariant-compiler verify constitution.accepted.json candidate.json
```
