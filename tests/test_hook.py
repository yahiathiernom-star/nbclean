"""Tests for the Jupyter post-save hook."""

from __future__ import annotations

import json
from pathlib import Path

from nbclean.hook import post_save_hook


def test_cleans_notebook_after_save(dirty_file: Path) -> None:
    post_save_hook(model={"type": "notebook"}, os_path=str(dirty_file), contents_manager=None)
    saved = json.loads(dirty_file.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][1]
    assert saved["cells"][1]["execution_count"] is None


def test_ignores_non_notebook_files(dirty_file: Path) -> None:
    before = dirty_file.read_bytes()
    post_save_hook(model={"type": "file"}, os_path=str(dirty_file), contents_manager=None)
    assert dirty_file.read_bytes() == before


def test_ignores_non_ipynb_path(dirty_file: Path) -> None:
    before = dirty_file.read_bytes()
    post_save_hook(model={"type": "notebook"}, os_path="notes.txt", contents_manager=None)
    assert dirty_file.read_bytes() == before


def test_missing_file_is_silent() -> None:
    # Must not raise: a hook can never break a save.
    post_save_hook(
        model={"type": "notebook"}, os_path="/nonexistent/x.ipynb", contents_manager=None
    )


def test_invalid_json_is_silent(tmp_path: Path) -> None:
    broken = tmp_path / "broken.ipynb"
    broken.write_text("{not json", encoding="utf-8")
    post_save_hook(model={"type": "notebook"}, os_path=str(broken), contents_manager=None)
    assert broken.read_text(encoding="utf-8") == "{not json"
