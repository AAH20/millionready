from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from millionready.cli import main


class CliTests(unittest.TestCase):
    def test_init_and_scan_emit_all_distribution_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "app.py").write_text("print('demo')\n", encoding="utf-8")
            self.assertEqual(main(["init", str(root)]), 0)
            self.assertTrue((root / "millionready.json").exists())
            self.assertEqual(main(["scan", str(root), "--fail-on", "none"]), 0)
            output = root / ".millionready"
            self.assertTrue((output / "production-proof.md").exists())
            self.assertTrue((output / "report.json").exists())
            self.assertTrue((output / "results.sarif").exists())
            self.assertTrue((output / "badge.txt").exists())
            json.loads((output / "report.json").read_text(encoding="utf-8"))

    def test_github_summary_is_appended(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary = root / "summary.md"
            (root / "app.py").write_text("print('demo')\n", encoding="utf-8")
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}):
                result = main(
                    ["scan", str(root), "--fail-on", "none", "--github-summary"]
                )
            self.assertEqual(result, 0)
            self.assertIn("MillionReady Production Proof", summary.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
