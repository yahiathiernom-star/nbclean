"""``nbclean`` command line: clean notebooks, check them, inspect the install."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from nbclean import __version__
from nbclean.cleaner import clean_file, needs_cleaning
from nbclean.install import install_config, status


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the ``nbclean`` command."""
    parser = argparse.ArgumentParser(
        prog="nbclean",
        description="Remove outputs and volatile metadata from Jupyter notebooks.",
    )
    parser.add_argument("paths", nargs="*", type=Path, help="Notebook files (.ipynb)")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Do not write: exit 1 if any notebook would be changed.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show whether nbclean is installed and enabled for Jupyter.",
    )
    parser.add_argument(
        "--install-config",
        action="store_true",
        help="Copy the Jupyter auto-enable config (useful after an editable install).",
    )
    parser.add_argument(
        "--user",
        action="store_true",
        help="With --install-config: write to the user config dir instead of the environment.",
    )
    parser.add_argument("--version", action="version", version=f"nbclean {__version__}")
    return parser


def print_status() -> int:
    """Print the install status; exit code 0 when active, 1 otherwise."""
    current = status()
    print(f"nbclean {current.version}")
    print(
        "jupyter_server: "
        + ("installed" if current.jupyter_server_installed else "not installed")
    )
    if current.config_files:
        for path, enabled in current.config_files:
            print(f"config: {path} ({'enabled' if enabled else 'disabled'})")
    else:
        print("config: not found")
    print(f"active: {'yes' if current.active else 'no'}")
    if not current.active:
        print("Run 'nbclean --install-config' (or pip install without -e) to enable it.")
    else:
        print("Restart Jupyter if you just installed or changed the config.")
    return 0 if current.active else 1


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; returns the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.status:
        return print_status()
    if args.install_config:
        target = install_config(user=args.user)
        print(f"config installed: {target}")
        print("Restart Jupyter to activate nbclean.")
        return 0
    if not args.paths:
        parser.error("provide notebook paths, or use --status / --install-config")
    failed = 0
    dirty = 0
    for path in args.paths:
        if path.suffix != ".ipynb":
            failed += 1
            print(f"error: {path}: not a notebook (.ipynb)", file=sys.stderr)
            continue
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
