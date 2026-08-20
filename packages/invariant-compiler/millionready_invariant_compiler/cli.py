from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .io import (
    accept,
    load_constitution,
    verification_markdown,
    write_changeproof_contract,
    write_constitution,
    write_verification,
)
from .mine import mine
from .otlp import load_traces
from .verify import verify


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="invariant-compiler",
        description="Turn OpenTelemetry behavior into reviewed, executable invariants.",
    )
    parser.add_argument("--version", action="version", version="MillionReady Invariant Compiler 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)

    learn = commands.add_parser("learn")
    learn.add_argument("traces")
    learn.add_argument("--correlation", required=True)
    learn.add_argument("--minimum-support", type=float, default=0.95)
    learn.add_argument("--minimum-samples", type=int, default=3)
    learn.add_argument("--output", default="constitution.proposed.json")

    accept_parser = commands.add_parser("accept")
    accept_parser.add_argument("constitution")
    selection = accept_parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true")
    selection.add_argument("--ids", nargs="+")
    accept_parser.add_argument("--output", default="constitution.accepted.json")

    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("--constitution", required=True)
    verify_parser.add_argument("--traces", required=True)
    verify_parser.add_argument("--output", default="constitution-verification.json")
    verify_parser.add_argument("--markdown")
    verify_parser.add_argument("--github-summary", action="store_true")

    compile_parser = commands.add_parser("compile")
    compile_parser.add_argument("constitution")
    compile_parser.add_argument("--constitution-path", default="constitution.accepted.json")
    compile_parser.add_argument("--traces-path", default="candidate-traces.json")
    compile_parser.add_argument("--output", default="changeproof.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "learn":
            return _learn(args)
        if args.command == "accept":
            return _accept(args)
        if args.command == "verify":
            return _verify(args)
        if args.command == "compile":
            return _compile(args)
    except (OSError, ValueError) as error:
        print(f"Invariant Compiler: {error}", file=sys.stderr)
        return 2
    return 2


def _learn(args: argparse.Namespace) -> int:
    traces = load_traces(Path(args.traces))
    constitution = mine(traces, args.correlation, args.minimum_support, args.minimum_samples)
    write_constitution(Path(args.output), constitution)
    print(f"Learned {len(constitution.invariants)} proposed invariants from {constitution.source_traces} traces")
    print(f"Review required: {args.output}")
    return 0


def _accept(args: argparse.Namespace) -> int:
    constitution = load_constitution(Path(args.constitution))
    accepted = accept(constitution, None if args.all else set(args.ids))
    write_constitution(Path(args.output), accepted)
    count = sum(item.status == "accepted" for item in accepted.invariants)
    print(f"Accepted {count} invariants into {args.output}")
    return 0


def _verify(args: argparse.Namespace) -> int:
    constitution = load_constitution(Path(args.constitution))
    report = verify(constitution, load_traces(Path(args.traces)))
    write_verification(Path(args.output), report)
    document = verification_markdown(report)
    if args.markdown:
        Path(args.markdown).write_text(document, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if args.github_summary and summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(document)
    print(f"Constitution: {'PASS' if report.passed else 'FAIL'}")
    print(f"Violations: {len(report.violations)}")
    return 0 if report.passed else 1


def _compile(args: argparse.Namespace) -> int:
    constitution = load_constitution(Path(args.constitution))
    if not any(item.status == "accepted" for item in constitution.invariants):
        raise ValueError("constitution has no accepted invariants")
    write_changeproof_contract(
        Path(args.output), args.constitution_path, args.traces_path
    )
    print(f"Compiled ChangeProof contract: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
