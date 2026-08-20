from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .engine import compare
from .gitrefs import snapshots
from .models import ProofContract
from .render import json_report, markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="changeproof",
        description="Disprove unsafe pull requests with executable production invariants.",
    )
    parser.add_argument("--version", action="version", version="MillionReady ChangeProof 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)
    compare_parser = commands.add_parser("compare")
    compare_parser.add_argument("base")
    compare_parser.add_argument("head")
    compare_parser.add_argument("--contract", required=True)
    compare_parser.add_argument("--output-dir", default=".changeproof")
    compare_parser.add_argument("--github-summary", action="store_true")
    git_parser = commands.add_parser("git", help="Compare two refs from one Git repository")
    git_parser.add_argument("--repository", default=".")
    git_parser.add_argument("--base-ref", required=True)
    git_parser.add_argument("--head-ref", default="HEAD")
    git_parser.add_argument("--contract", required=True)
    git_parser.add_argument("--output-dir", default=".changeproof")
    git_parser.add_argument("--github-summary", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    contracts = _load_contracts(Path(args.contract))
    if args.command == "git":
        try:
            with snapshots(Path(args.repository), args.base_ref, args.head_ref) as (base, head):
                report = compare(base, head, contracts)
        except ValueError as error:
            print(f"ChangeProof: {error}", file=sys.stderr)
            return 2
    else:
        report = compare(Path(args.base), Path(args.head), contracts)
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    document = markdown(report)
    (output / "change-proof.md").write_text(document, encoding="utf-8")
    (output / "report.json").write_text(json_report(report), encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if args.github_summary and summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(document)
    verdict = "PASS" if report.merge_allowed else "BLOCKED"
    print(f"ChangeProof: {verdict}")
    print(f"Executable regressions: {len(report.executable_regressions)}")
    print(f"Report: {output / 'change-proof.md'}")
    return 0 if report.merge_allowed else 1


def _load_contracts(path: Path) -> tuple[ProofContract, ...]:
    value = json.loads(path.read_text(encoding="utf-8"))
    proofs = value.get("proofs") if isinstance(value, dict) else None
    if not isinstance(proofs, list) or not proofs:
        raise SystemExit("contract file must define a non-empty proofs array")
    try:
        return tuple(ProofContract.from_dict(item) for item in proofs)
    except (KeyError, TypeError, ValueError) as error:
        raise SystemExit(f"invalid proof contract: {error}") from error


if __name__ == "__main__":
    raise SystemExit(main())
