"""Command-line interface for inbox-triage."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .core import classify, load_messages, parse_date, render_digest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inbox-triage",
        description="Classify exported messages into needs-reply / deadline-bill / "
                    "info-only and print a Markdown digest.",
    )
    parser.add_argument("input", type=Path, help="JSON list of {sender, subject, body, date}")
    parser.add_argument("-o", "--output", type=Path, help="write digest here (default: stdout)")
    parser.add_argument(
        "--today", help="treat this ISO date as today (default: system date); useful for testing"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.input.is_file():
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 2
    today = parse_date(args.today) if args.today else date.today()
    if today is None:
        print(f"error: --today must be an ISO date, got {args.today!r}", file=sys.stderr)
        return 2
    try:
        messages = load_messages(args.input)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    digest = render_digest([classify(m) for m in messages], today)
    if args.output:
        args.output.write_text(digest, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        sys.stdout.write(digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
