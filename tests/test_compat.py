"""Reliability and compatibility regression tests (M2).

Covers rich notebooks (images, attachments, widgets, custom metadata),
strict content preservation, malformed/inaccessible files, file permissions
and chaining with an existing post-save hook.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from nbclean.cleaner import clean_file, clean_notebook
from nbclean.config import CleanConfig
from nbclean.server_extension import _load_jupyter_server_extension


def make_rich_notebook() -> dict[str, Any]:
    """Notebook with image/error outputs, attachments, widgets and custom metadata."""
    return {
        "cells": [
            {
                "cell_type": "markdown",
                "id": "md",
                "metadata": {"custom": {"a": 1}, "tags": ["intro"]},
                "attachments": {"img.png": {"image/png": "iVBORw0KGgo="}},
                "source": ["![img](attachment:img.png)\n", "Été — « accents » 🚀"],
            },
            {
                "cell_type": "code",
                "execution_count": 12,
                "id": "code",
                "metadata": {"collapsed": True, "scrolled": True},
                "outputs": [
                    {
                        "data": {
                            "image/png": "iVBORw0KGgoAAAANSUhEUg==",
                            "text/plain": ["<Figure>"],
                        },
                        "execution_count": 12,
                        "metadata": {},
                        "output_type": "display_data",
                    },
                    {
                        "ename": "ValueError",
                        "evalue": "boom",
                        "output_type": "error",
                        "traceback": ["Traceback ..."],
                    },
                ],
                "source": "print('unicode ✓')",  # string source form
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "id": "empty",
                "metadata": {},
                "outputs": [],
                "source": [],
            },
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12.0"},
            "widgets": {"application/vnd.jupyter.widget-state+json": {"state": {"x": {}}}},
            "colab": {"provenance": ["https://colab.research.google.com/"]},
            "custom": 42,
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def test_rich_notebook_cleans_outputs_but_keeps_content() -> None:
    notebook = make_rich_notebook()
    cleaned = clean_notebook(notebook)
    markdown, code = cleaned["cells"][0], cleaned["cells"][1]
    assert markdown["attachments"] == notebook["cells"][0]["attachments"]
    assert markdown["source"] == notebook["cells"][0]["source"]
    assert code["source"] == "print('unicode ✓')"
    assert "outputs" not in code
    assert code["execution_count"] is None
    assert set(cleaned["metadata"]) == {"kernelspec", "language_info"}
    # the result is still valid serialisable JSON
    assert json.loads(json.dumps(cleaned)) == cleaned


def test_source_cell_type_and_attachments_never_modified() -> None:
    notebook = make_rich_notebook()
    cleaned = clean_notebook(notebook)
    for original, cleaned_cell in zip(notebook["cells"], cleaned["cells"], strict=True):
        assert cleaned_cell["source"] == original["source"]
        assert cleaned_cell["cell_type"] == original["cell_type"]
        assert cleaned_cell.get("attachments") == original.get("attachments")
        assert cleaned_cell.get("id") == original.get("id")


def test_widgets_metadata_is_stripped_by_default() -> None:
    cleaned = clean_notebook(make_rich_notebook())
    assert "widgets" not in cleaned["metadata"]


def test_widgets_metadata_can_be_kept_by_config() -> None:
    config = CleanConfig(
        keep_notebook_metadata=frozenset({"kernelspec", "language_info", "widgets"})
    )
    cleaned = clean_notebook(make_rich_notebook(), config)
    assert "widgets" in cleaned["metadata"]


def test_custom_metadata_is_stripped() -> None:
    cleaned = clean_notebook(make_rich_notebook())
    assert "colab" not in cleaned["metadata"]
    assert "custom" not in cleaned["metadata"]
    assert cleaned["cells"][0]["metadata"] == {"tags": ["intro"]}


def test_already_clean_notebook_is_not_rewritten(tmp_path: Path) -> None:
    path = tmp_path / "clean.ipynb"
    # Deliberately unusual formatting: cleaning must not touch the bytes.
    path.write_text(
        json.dumps(clean_notebook(make_rich_notebook()), indent=4, ensure_ascii=True),
        encoding="utf-8",
    )
    before = path.read_bytes()
    assert clean_file(path) is False
    assert path.read_bytes() == before


def test_malformed_json_raises_value_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.ipynb"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        clean_file(path)


def test_invalid_notebook_structure_raises_value_error(tmp_path: Path) -> None:
    path = tmp_path / "not-a-notebook.ipynb"
    path.write_text(
        json.dumps({"cells": "nope", "metadata": {}, "nbformat": 4, "nbformat_minor": 5}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="cells"):
        clean_file(path)


def test_binary_file_raises_unicode_error(tmp_path: Path) -> None:
    path = tmp_path / "binary.ipynb"
    path.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(UnicodeDecodeError):
        clean_file(path)


def test_missing_file_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        clean_file(tmp_path / "missing.ipynb")


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="POSIX permissions only")
def test_unreadable_file_raises_permission_error(tmp_path: Path) -> None:
    path = tmp_path / "locked.ipynb"
    path.write_text(json.dumps(make_rich_notebook()), encoding="utf-8")
    path.chmod(0o000)
    try:
        with pytest.raises(PermissionError):
            clean_file(path)
    finally:
        path.chmod(0o644)


def test_clean_file_preserves_permissions(tmp_path: Path) -> None:
    path = tmp_path / "dirty.ipynb"
    path.write_text(json.dumps(make_rich_notebook()), encoding="utf-8")
    path.chmod(0o640)
    assert clean_file(path) is True
    assert stat.S_IMODE(path.stat().st_mode) == 0o640


def test_previous_hook_error_propagates_but_cleaning_still_runs(tmp_path: Path) -> None:
    notebook_path = tmp_path / "nb.ipynb"
    notebook_path.write_text(json.dumps(make_rich_notebook()), encoding="utf-8")

    def failing_hook(**kwargs: Any) -> None:
        raise RuntimeError("boom")

    contents_manager = SimpleNamespace(post_save_hook=failing_hook)
    serverapp = SimpleNamespace(
        contents_manager=contents_manager, log=SimpleNamespace(info=lambda *a, **k: None)
    )
    _load_jupyter_server_extension(serverapp)
    with pytest.raises(RuntimeError, match="boom"):
        contents_manager.post_save_hook(
            model={"type": "notebook"},
            os_path=str(notebook_path),
            contents_manager=contents_manager,
        )
    saved = json.loads(notebook_path.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][1]
