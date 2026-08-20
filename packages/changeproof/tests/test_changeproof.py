from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from millionready_changeproof.cli import main
from millionready_changeproof.engine import compare
from millionready_changeproof.models import ProofContract
from millionready_changeproof.render import markdown


class ChangeProofTests(unittest.TestCase):
    def _revision(self, parent: Path, name: str, *, passes: bool) -> Path:
        root = parent / name
        root.mkdir()
        exit_code = 0 if passes else 1
        (root / "proof.py").write_text(
            f"print('counterexample from {name}')\nraise SystemExit({exit_code})\n",
            encoding="utf-8",
        )
        (root / "app.py").write_text("print('application')\n", encoding="utf-8")
        return root

    def test_base_pass_head_fail_is_blocking_regression(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            base = self._revision(parent, "base", passes=True)
            head = self._revision(parent, "head", passes=False)
            contract = ProofContract(
                proof_id="CP-TEST-001",
                title="Test proof",
                command=("python3", "proof.py"),
                invariant="MR-STATE-001",
            )
            report = compare(base, head, (contract,))
            self.assertFalse(report.merge_allowed)
            self.assertEqual(report.proofs[0].classification, "regression")
            self.assertIn("counterexample from head", markdown(report))

    def test_existing_failure_does_not_create_change_regression(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            base = self._revision(parent, "base", passes=False)
            head = self._revision(parent, "head", passes=False)
            contract = ProofContract(
                proof_id="CP-TEST-002",
                title="Existing failure",
                command=("python3", "proof.py"),
                invariant="MR-STATE-001",
            )
            report = compare(base, head, (contract,))
            self.assertTrue(report.merge_allowed)
            self.assertEqual(report.proofs[0].classification, "stable-fail")

    def test_cli_writes_blocking_report(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            base = self._revision(parent, "base", passes=True)
            head = self._revision(parent, "head", passes=False)
            contract = parent / "changeproof.json"
            contract.write_text(
                json.dumps(
                    {
                        "proofs": [
                            {
                                "proof_id": "CP-TEST-003",
                                "title": "CLI proof",
                                "command": ["python3", "proof.py"],
                                "invariant": "MR-STATE-001"
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            output = parent / "output"
            result = main(
                [
                    "compare",
                    str(base),
                    str(head),
                    "--contract",
                    str(contract),
                    "--output-dir",
                    str(output),
                ]
            )
            self.assertEqual(result, 1)
            self.assertIn("Merge verdict: **BLOCKED**", (output / "change-proof.md").read_text())

    def test_git_refs_are_materialized_and_compared(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(["git", "init", "-b", "main"], cwd=repository, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "ChangeProof Test"], cwd=repository, check=True)
            subprocess.run(["git", "config", "user.email", "changeproof@example.test"], cwd=repository, check=True)
            (repository / "proof.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=repository, check=True, capture_output=True)
            base_ref = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=repository, check=True, capture_output=True, text=True
            ).stdout.strip()
            (repository / "proof.py").write_text(
                "print('git ref counterexample')\nraise SystemExit(1)\n", encoding="utf-8"
            )
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-m", "head"], cwd=repository, check=True, capture_output=True)
            contract = repository / "changeproof.json"
            contract.write_text(
                json.dumps(
                    {
                        "proofs": [
                            {
                                "proof_id": "CP-GIT-001",
                                "title": "Git proof",
                                "command": ["python3", "proof.py"],
                                "invariant": "MR-STATE-001"
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            output = repository / "output"
            result = main(
                [
                    "git",
                    "--repository",
                    str(repository),
                    "--base-ref",
                    base_ref,
                    "--head-ref",
                    "HEAD",
                    "--contract",
                    str(contract),
                    "--output-dir",
                    str(output),
                ]
            )
            self.assertEqual(result, 1)
            self.assertIn("git ref counterexample", (output / "change-proof.md").read_text())


if __name__ == "__main__":
    unittest.main()
