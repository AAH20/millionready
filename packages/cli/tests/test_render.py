from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from millionready.engine import analyze
from millionready.render import badge, json_report, markdown, sarif


class RenderTests(unittest.TestCase):
    def _report(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "app.py").write_text("print('hello')\n", encoding="utf-8")
        return analyze(root)

    def test_markdown_contains_proof_and_rollback(self) -> None:
        document = markdown(self._report())
        self.assertIn("# MillionReady Production Proof", document)
        self.assertIn("**Proof required:**", document)
        self.assertIn("**Rollback:**", document)

    def test_json_round_trips(self) -> None:
        payload = json.loads(json_report(self._report()))
        self.assertIn("score", payload)
        self.assertEqual(len(payload["findings"]), 10)

    def test_sarif_has_one_result_per_failure(self) -> None:
        report = self._report()
        payload = json.loads(sarif(report))
        self.assertEqual(
            len(payload["runs"][0]["results"]),
            sum(finding.status == "fail" for finding in report.findings),
        )

    def test_badge_is_shareable(self) -> None:
        value = badge(self._report())
        self.assertTrue(value.startswith("https://img.shields.io/badge/MillionReady-"))


if __name__ == "__main__":
    unittest.main()
