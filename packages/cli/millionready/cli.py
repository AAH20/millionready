from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .engine import analyze
from .models import Objective
from .render import badge, json_report, markdown, sarif, write

DEFAULT_CONFIG = {
    "requests_per_day": 1_000_000,
    "availability_percent": 99.9,
    "p99_latency_ms": 500,
    "maximum_monthly_cost_usd": 10_000,
    "recovery_time_minutes": 60,
    "recovery_point_minutes": 15,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="millionready",
        description="Generate evidence-backed production readiness proofs.",
    )
    parser.add_argument("--version", action="version", version="MillionReady 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="Create a reviewable objective file")
    init.add_argument("path", nargs="?", default=".")

    scan = commands.add_parser("scan", help="Analyze a repository")
    scan.add_argument("path", nargs="?", default=".")
    scan.add_argument("--config", help="Path to a MillionReady JSON objective")
    scan.add_argument("--output-dir", default=".millionready")
    scan.add_argument("--format", choices=("markdown", "json", "sarif", "all"), default="all")
    scan.add_argument("--github-summary", action="store_true")
    scan.add_argument("--fail-on", choices=("critical", "high", "medium", "none"), default="critical")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "init":
        return _init(Path(args.path))
    if args.command == "scan":
        return _scan(args)
    return 2


def _init(root: Path) -> int:
    target = root.resolve() / "millionready.json"
    if target.exists():
        print(f"Refusing to overwrite {target}", file=sys.stderr)
        return 2
    write(target, json.dumps(DEFAULT_CONFIG, indent=2) + "\n")
    print(f"Created {target}")
    return 0


def _scan(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    objective = _load_objective(Path(args.config)) if args.config else _discover_objective(root)
    report = analyze(root, objective)
    output = root / args.output_dir
    document = markdown(report)

    if args.format in {"markdown", "all"}:
        write(output / "production-proof.md", document)
    if args.format in {"json", "all"}:
        write(output / "report.json", json_report(report))
    if args.format in {"sarif", "all"}:
        write(output / "results.sarif", sarif(report))
    write(output / "badge.txt", badge(report) + "\n")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if args.github_summary and summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as handle:
            handle.write(document)

    print(f"MillionReady: {report.score}/100 ({report.grade})")
    print(f"Blockers: {len(report.blockers)}")
    print(f"Report: {output / 'production-proof.md'}")
    return _exit_code(report, args.fail_on)


def _discover_objective(root: Path) -> Objective:
    candidate = root / "millionready.json"
    return _load_objective(candidate) if candidate.exists() else Objective()


def _load_objective(path: Path) -> Objective:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"Cannot load objective {path}: {error}") from error
    if not isinstance(value, dict):
        raise SystemExit(f"Objective {path} must contain a JSON object")
    try:
        return Objective.from_dict(value)
    except (TypeError, ValueError) as error:
        raise SystemExit(f"Invalid objective {path}: {error}") from error


def _exit_code(report, threshold: str) -> int:
    if threshold == "none":
        return 0
    ranks = {"critical": 3, "high": 2, "medium": 1, "low": 0}
    target = ranks[threshold]
    return int(
        any(
            finding.status == "fail" and ranks[finding.severity] >= target
            for finding in report.findings
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
