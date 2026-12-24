"""Pure cleaning engine: notebook JSON in, cleaned notebook JSON out."""

from __future__ import annotations

import json
import os
import stat
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any

from nbclean.config import CleanConfig

Notebook = dict[str, Any]

#: Notebooks larger than this are refused (JSON parsing the whole document
#: into memory is the point of no return). Configurable at import time.
MAX_NOTEBOOK_BYTES = 100 * 1024 * 1024


def _validate(notebook: object) -> None:
    """Reject anything that is not a well-formed notebook document."""
    if not isinstance(notebook, dict):
        raise ValueError("Notebook must be a JSON object (dict)")
    cells = notebook.get("cells")
    if not isinstance(cells, list):
        raise ValueError("Notebook has no 'cells' list")
    metadata = notebook.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("Notebook 'metadata' must be an object")
    for index, cell in enumerate(cells):
        if not isinstance(cell, dict):
            raise ValueError(f"Cell {index} is not an object")
        cell_type = cell.get("cell_type")
        if not isinstance(cell_type, str) or not cell_type:
            raise ValueError(f"Cell {index} has no valid 'cell_type'")
        source = cell.get("source")
        valid_source = isinstance(source, str) or (
            isinstance(source, list) and all(isinstance(part, str) for part in source)
        )
        if not valid_source:
            raise ValueError(f"Cell {index} has an invalid 'source'")
        if "metadata" in cell and not isinstance(cell["metadata"], dict):
            raise ValueError(f"Cell {index} has an invalid 'metadata'")
        if "outputs" in cell and not isinstance(cell["outputs"], list):
            raise ValueError(f"Cell {index} has invalid 'outputs'")
        execution_count = cell.get("execution_count")
        if execution_count is not None and not isinstance(execution_count, int):
            raise ValueError(f"Cell {index} has an invalid 'execution_count'")


def clean_notebook(notebook: Notebook, config: CleanConfig | None = None) -> Notebook:
    """Return a cleaned deep copy of ``notebook``.

    The input is never modified. Cell sources, markdown and attachments are
    preserved; outputs, execution counters and volatile metadata are removed
    according to ``config``. Malformed notebooks raise :class:`ValueError`.
    """
    cfg = config or CleanConfig()
    _validate(notebook)
    cleaned: Notebook = deepcopy(notebook)

    for cell in cleaned["cells"]:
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
    """Read and validate a notebook file (size-capped, no silent corruption)."""
    size = path.stat().st_size
    if size > MAX_NOTEBOOK_BYTES:
        raise ValueError(
            f"Notebook is too large ({size} bytes > {MAX_NOTEBOOK_BYTES} bytes limit)"
        )
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except RecursionError as exc:
        raise ValueError("Notebook JSON is too deeply nested") from exc
    _validate(data)
    return data


def needs_cleaning(path: str | os.PathLike[str], config: CleanConfig | None = None) -> bool:
    """Return ``True`` if cleaning ``path`` would change it (never writes)."""
    notebook = _read(Path(path).resolve(strict=True))
    return clean_notebook(notebook, config) != notebook


def clean_file(path: str | os.PathLike[str], config: CleanConfig | None = None) -> bool:
    """Clean a notebook file in place.

    The file is only rewritten when something actually changed. The rewrite is
    atomic: a securely created temporary file (unpredictable name, same
    directory) is verified, given the original permissions, then replaced with
    ``os.replace``. Symlinked paths are resolved first so the real file is
    cleaned and the link preserved. Concurrent replacements are detected and
    retried on the fresh content. Returns ``True`` when the file was rewritten.
    """
    file_path = Path(path)
    real_path = file_path.resolve(strict=True)
    for _attempt in range(3):
        before = real_path.stat()
        notebook = _read(real_path)
        cleaned = clean_notebook(notebook, config)
        if cleaned == notebook:
            return False
        payload = json.dumps(cleaned, indent=1, ensure_ascii=False) + "\n"

        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{real_path.name}.", suffix=".nbclean-tmp", dir=real_path.parent
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp_path, stat.S_IMODE(before.st_mode))
            # Verify what we are about to install before replacing the original.
            with tmp_path.open(encoding="utf-8") as handle:
                if json.load(handle) != cleaned:
                    raise OSError(f"nbclean verification failed for {real_path}")
            after = real_path.stat()
            if (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino):
                continue  # replaced by someone else: retry on the fresh content
            os.replace(tmp_path, real_path)
            return True
        finally:
            tmp_path.unlink(missing_ok=True)
    raise OSError(f"{real_path} kept changing while being cleaned")
