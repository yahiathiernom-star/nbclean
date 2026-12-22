"""Pure cleaning engine: notebook JSON in, cleaned notebook JSON out."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from nbclean.config import CleanConfig

Notebook = dict[str, Any]


def _validate(notebook: object) -> None:
    if not isinstance(notebook, dict):
        raise ValueError("Notebook must be a JSON object (dict)")
    cells = notebook.get("cells")
    if not isinstance(cells, list):
        raise ValueError("Notebook has no 'cells' list")


def clean_notebook(notebook: Notebook, config: CleanConfig | None = None) -> Notebook:
    """Return a cleaned deep copy of ``notebook``.

    The input is never modified. Cell sources, markdown and attachments are
    preserved; outputs, execution counters and volatile metadata are removed
    according to ``config``.
    """
    cfg = config or CleanConfig()
    _validate(notebook)
    cleaned: Notebook = deepcopy(notebook)

    for cell in cleaned["cells"]:
        if not isinstance(cell, dict):
            continue
        if cfg.strip_outputs:
            cell.pop("outputs", None)
        if cfg.reset_execution_counts and "execution_count" in cell:
            cell["execution_count"] = None
        metadata = cell.get("metadata")
        if isinstance(metadata, dict):
            cell["metadata"] = {
                key: value for key, value in metadata.items() if key in cfg.keep_cell_metadata
            }

    metadata = cleaned.get("metadata")
    cleaned["metadata"] = (
        {key: value for key, value in metadata.items() if key in cfg.keep_notebook_metadata}
        if isinstance(metadata, dict)
        else {}
    )
    return cleaned


def _read(path: Path) -> Notebook:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    _validate(data)
    return data


def needs_cleaning(path: str | os.PathLike[str], config: CleanConfig | None = None) -> bool:
    """Return ``True`` if cleaning ``path`` would change it (never writes)."""
    notebook = _read(Path(path))
    return clean_notebook(notebook, config) != notebook


def clean_file(path: str | os.PathLike[str], config: CleanConfig | None = None) -> bool:
    """Clean a notebook file in place.

    The file is only rewritten when something actually changed (atomic
    replace), so already-clean notebooks keep their bytes and mtime.
    Returns ``True`` when the file was rewritten.
    """
    file_path = Path(path)
    notebook = _read(file_path)
    cleaned = clean_notebook(notebook, config)
    if cleaned == notebook:
        return False
    payload = json.dumps(cleaned, indent=1, ensure_ascii=False) + "\n"
    tmp_path = file_path.with_name(file_path.name + ".nbclean-tmp")
    mode = file_path.stat().st_mode
    try:
        tmp_path.write_text(payload, encoding="utf-8")
        os.chmod(tmp_path, mode & 0o7777)
        os.replace(tmp_path, file_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return True
