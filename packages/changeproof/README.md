# MillionReady ChangeProof

Runs identical production-invariant experiments against a base revision and a
proposed revision. A pull request is blocked only when the base passes and the
head fails the same deterministic proof contract.

```bash
changeproof compare path/to/base path/to/head --contract changeproof.json
```
