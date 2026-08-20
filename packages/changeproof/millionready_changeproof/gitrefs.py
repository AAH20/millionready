from __future__ import annotations

import io
import subprocess
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def snapshots(repository: Path, base_ref: str, head_ref: str) -> Iterator[tuple[Path, Path]]:
    repository = repository.resolve()
    with tempfile.TemporaryDirectory(prefix="changeproof-") as directory:
        root = Path(directory)
        base = root / "base"
        head = root / "head"
        base.mkdir()
        head.mkdir()
        _extract_ref(repository, base_ref, base)
        _extract_ref(repository, head_ref, head)
        yield base, head


def _extract_ref(repository: Path, ref: str, destination: Path) -> None:
    process = subprocess.run(
        ["git", "archive", "--format=tar", ref],
        cwd=repository,
        capture_output=True,
        check=False,
    )
    if process.returncode != 0:
        message = process.stderr.decode(errors="replace").strip()
        raise ValueError(f"cannot materialize git ref {ref!r}: {message}")
    with tarfile.open(fileobj=io.BytesIO(process.stdout), mode="r:") as archive:
        _validate_members(archive, destination)
        archive.extractall(destination)


def _validate_members(archive: tarfile.TarFile, destination: Path) -> None:
    destination = destination.resolve()
    for member in archive.getmembers():
        resolved = (destination / member.name).resolve()
        if destination not in resolved.parents and resolved != destination:
            raise ValueError(f"unsafe path in git archive: {member.name}")
        if member.issym() or member.islnk():
            raise ValueError(f"links are not permitted in proof snapshots: {member.name}")
