"""``nbclean`` command line: clean notebooks manually or check them in CI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from nbclean import __version__
from nbclean.cleaner import clean_file, needs_cleaning


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the ``nbclean`` command."""
    parser = argparse.ArgumentParser(
        prog="nbclean",
        description="Remove outputs and volatile metadata from Jupyter notebooks.",
    )
    parser.add_argument("paths", nargs="+", type=Path, help="Notebook files (.ipynb)")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Do not write: exit 1 if any notebook would be changed.",
    )
    parser.add_argument("--version", action="version", version=f"nbclean {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; returns the process exit code."""
    args = build_parser().parse_args(argv)
    failed = 0
    dirty = 0
    for path in args.paths:
        try:
            if args.check:
                if needs_cleaning(path):
                    dirty += 1
                    print(f"would clean: {path}")
                else:
                    print(f"clean: {path}")
            else:
                rewritten = clean_file(path)
                print(f"{'cleaned' if rewritten else 'unchanged'}: {path}")
        except Exception as exc:  # noqa: BLE001 - report and keep going
            failed += 1
            print(f"error: {path}: {exc}", file=sys.stderr)
    if failed:
        return 2
    if args.check and dirty:
        return 1
    return 0
