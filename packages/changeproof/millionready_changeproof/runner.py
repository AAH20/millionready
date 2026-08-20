from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from .models import Execution, ProofContract

MAX_CAPTURE_CHARS = 8_000


def execute(contract: ProofContract, root: Path, revision: str) -> Execution:
    started = time.monotonic()
    environment = os.environ.copy()
    environment["MILLIONREADY_REVISION"] = revision
    try:
        process = subprocess.run(
            contract.command,
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=contract.timeout_seconds,
            check=False,
        )
        return Execution(
            revision=revision,  # type: ignore[arg-type]
            passed=process.returncode == 0,
            exit_code=process.returncode,
            duration_ms=_duration_ms(started),
            stdout=process.stdout[-MAX_CAPTURE_CHARS:],
            stderr=process.stderr[-MAX_CAPTURE_CHARS:],
        )
    except subprocess.TimeoutExpired as error:
        return Execution(
            revision=revision,  # type: ignore[arg-type]
            passed=False,
            exit_code=None,
            duration_ms=_duration_ms(started),
            stdout=_decode(error.stdout)[-MAX_CAPTURE_CHARS:],
            stderr=_decode(error.stderr)[-MAX_CAPTURE_CHARS:],
            timed_out=True,
        )


def _duration_ms(started: float) -> int:
    return round((time.monotonic() - started) * 1_000)


def _decode(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value.decode(errors="replace") if isinstance(value, bytes) else value
