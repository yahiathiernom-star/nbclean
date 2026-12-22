"""Tests for the pure cleaning engine and file helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from nbclean.cleaner import clean_file, clean_notebook, needs_cleaning
from nbclean.config import CleanConfig


def test_removes_outputs_and_resets_execution_counts(dirty_notebook: dict[str, Any]) -> None:
    cleaned = clean_notebook(dirty_notebook)
    code_cell = cleaned["cells"][1]
    assert "outputs" not in code_cell
    assert code_cell["execution_count"] is None


def test_preserves_source_and_markdown(dirty_notebook: dict[str, Any]) -> None:
    cleaned = clean_notebook(dirty_notebook)
    assert cleaned["cells"][0]["source"] == dirty_notebook["cells"][0]["source"]
    assert cleaned["cells"][0]["cell_type"] == "markdown"
    assert cleaned["cells"][1]["source"] == dirty_notebook["cells"][1]["source"]


def test_keeps_only_allowed_cell_metadata(dirty_notebook: dict[str, Any]) -> None:
    cleaned = clean_notebook(dirty_notebook)
    assert cleaned["cells"][1]["metadata"] == {"tags": ["keep-me"]}
    assert cleaned["cells"][0]["metadata"] == {}


def test_keeps_only_allowed_notebook_metadata(dirty_notebook: dict[str, Any]) -> None:
    cleaned = clean_notebook(dirty_notebook)
    assert set(cleaned["metadata"]) == {"kernelspec", "language_info"}
    assert cleaned["metadata"]["kernelspec"]["name"] == "python3"


def test_preserves_nbformat(dirty_notebook: dict[str, Any]) -> None:
    cleaned = clean_notebook(dirty_notebook)
    assert cleaned["nbformat"] == 4
    assert cleaned["nbformat_minor"] == 5


def test_does_not_mutate_input(dirty_notebook: dict[str, Any]) -> None:
    snapshot = json.loads(json.dumps(dirty_notebook))
    clean_notebook(dirty_notebook)
    assert dirty_notebook == snapshot


def test_custom_config_keeps_outputs(dirty_notebook: dict[str, Any]) -> None:
    cleaned = clean_notebook(dirty_notebook, CleanConfig(strip_outputs=False))
    assert "outputs" in cleaned["cells"][1]


def test_rejects_invalid_input() -> None:
    with pytest.raises(ValueError):
        clean_notebook({"metadata": {}})  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        clean_notebook([])  # type: ignore[arg-type]


def test_clean_file_rewrites_dirty_file(dirty_file: Path) -> None:
    assert clean_file(dirty_file) is True
    saved = json.loads(dirty_file.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][1]
    assert saved["cells"][1]["execution_count"] is None
    assert saved["cells"][0]["source"] == ["# Demo\n", "Some *markdown*."]


def test_clean_file_leaves_clean_file_untouched(clean_notebook_path: Path) -> None:
    before = clean_notebook_path.read_bytes()
    assert clean_file(clean_notebook_path) is False
    assert clean_notebook_path.read_bytes() == before


def test_clean_file_is_idempotent(dirty_file: Path) -> None:
    assert clean_file(dirty_file) is True
    after_first = dirty_file.read_bytes()
    assert clean_file(dirty_file) is False
    assert dirty_file.read_bytes() == after_first


def test_needs_cleaning(dirty_file: Path, clean_notebook_path: Path) -> None:
    assert needs_cleaning(dirty_file) is True
    assert needs_cleaning(clean_notebook_path) is False
    # never writes
    assert needs_cleaning(dirty_file) is True
