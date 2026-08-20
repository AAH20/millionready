from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from millionready.engine import analyze
from millionready.models import Objective


class EngineTests(unittest.TestCase):
    def test_fragile_service_exposes_retry_and_timeout_blockers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "app.py").write_text(
                """
import requests

def charge():
    for retry in range(3):
        requests.post("https://payments.example/charge")
""",
                encoding="utf-8",
            )
            report = analyze(root)
            failed = {finding.rule_id for finding in report.findings if finding.status == "fail"}
            self.assertIn("MR-TRAFFIC-001", failed)
            self.assertIn("MR-STATE-001", failed)
            self.assertLess(report.score, 80)

    def test_hand_written_attempt_loop_is_treated_as_retry_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "app.py").write_text(
                """
import requests
import time

def charge():
    for attempt in range(3):
        try:
            return requests.post("https://payments.example/charge")
        except requests.RequestException:
            time.sleep(2**attempt)
""",
                encoding="utf-8",
            )
            report = analyze(root)
            statuses = {finding.rule_id: finding.status for finding in report.findings}
            self.assertEqual(statuses["MR-STATE-001"], "fail")

    def test_full_idempotency_identifier_satisfies_retry_safety(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "checkout.py").write_text(
                """
def charge(gateway, order_id):
    idempotency_key = f"checkout:{order_id}"
    for attempt in range(3):
        try:
            return gateway.capture(idempotency_key)
        except ConnectionError:
            pass
""",
                encoding="utf-8",
            )
            report = analyze(root)
            statuses = {finding.rule_id: finding.status for finding in report.findings}
            self.assertEqual(statuses["MR-STATE-001"], "pass")

    def test_dependency_manifest_participates_in_database_detection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "requirements.txt").write_text("psycopg==3.2.9\n", encoding="utf-8")
            report = analyze(root)
            statuses = {finding.rule_id: finding.status for finding in report.findings}
            self.assertEqual(statuses["MR-DATA-001"], "fail")
            self.assertEqual(statuses["MR-DATA-002"], "fail")

    def test_evidence_can_satisfy_core_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflow = root / ".github" / "workflows"
            workflow.mkdir(parents=True)
            (workflow / "ci.yml").write_text("name: ci\n", encoding="utf-8")
            (root / "app.py").write_text(
                """
import requests
from opentelemetry import trace

def call(request_id):
    return requests.post("https://example.test", timeout=2, headers={"Idempotency-Key": request_id})

def healthz():
    return {"ready": True}
""",
                encoding="utf-8",
            )
            (root / "RECOVERY.md").write_text(
                "Recovery runbook: automated restore test. RTO 30m, RPO 5m.\n",
                encoding="utf-8",
            )
            report = analyze(root, Objective(recovery_time_minutes=30, recovery_point_minutes=5))
            statuses = {finding.rule_id: finding.status for finding in report.findings}
            self.assertEqual(statuses["MR-TRAFFIC-001"], "pass")
            self.assertEqual(statuses["MR-STATE-001"], "pass")
            self.assertEqual(statuses["MR-OBS-001"], "pass")
            self.assertEqual(statuses["MR-RECOVERY-001"], "pass")

    def test_database_requires_pool_and_migrations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "database.py").write_text(
                "from sqlalchemy import create_engine\n",
                encoding="utf-8",
            )
            report = analyze(root)
            statuses = {finding.rule_id: finding.status for finding in report.findings}
            self.assertEqual(statuses["MR-DATA-001"], "fail")
            self.assertEqual(statuses["MR-DATA-002"], "fail")


if __name__ == "__main__":
    unittest.main()
