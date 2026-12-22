"""Tests for the command line interface."""

from __future__ import annotations

import json
from pathlib import Path

from nbclean.cli import main


def test_cleans_file_in_place(dirty_file: Path) -> None:
    assert main([str(dirty_file)]) == 0
    saved = json.loads(dirty_file.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][1]


def test_check_reports_dirty_without_writing(dirty_file: Path) -> None:
    before = dirty_file.read_bytes()
    assert main(["--check", str(dirty_file)]) == 1
    assert dirty_file.read_bytes() == before


def test_check_passes_on_clean_file(clean_notebook_path: Path) -> None:
    assert main(["--check", str(clean_notebook_path)]) == 0


def test_missing_file_exits_with_error(tmp_path: Path) -> None:
    assert main([str(tmp_path / "missing.ipynb")]) == 2
