"""Pure cleaning engine: notebook JSON in, cleaned notebook JSON out."""

from __future__ import annotations

import json
import os
import re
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


CELL_TYPES = frozenset({"code", "markdown", "raw"})
OUTPUT_TYPES = frozenset({"execute_result", "display_data", "stream", "error"})
CELL_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
TOP_LEVEL_KEYS = frozenset({"cells", "metadata", "nbformat", "nbformat_minor"})
CELL_KEYS = {
    "code": frozenset({"id", "cell_type", "metadata", "source", "outputs", "execution_count"}),
    "markdown": frozenset({"id", "cell_type", "metadata", "source", "attachments"}),
    "raw": frozenset({"id", "cell_type", "metadata", "source", "attachments"}),
}


def _is_int(value: object) -> bool:
    """True for int but not bool (``bool`` is a subclass of ``int``)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_multiline_string(value: object) -> bool:
    return isinstance(value, str) or (
        isinstance(value, list) and all(isinstance(part, str) for part in value)
    )


def _validate_output(output: object, index: int, out_index: int) -> None:
    where = f"Cell {index} output {out_index}"
    if not isinstance(output, dict):
        raise ValueError(f"{where} is not an object")
    output_type = output.get("output_type")
    if not isinstance(output_type, str) or not output_type:
        raise ValueError(f"{where} has no valid 'output_type'")
    if output_type == "stream":
        if output.get("name") not in ("stdout", "stderr"):
            raise ValueError(f"{where} has an invalid stream 'name'")
        if not _is_multiline_string(output.get("text")):
            raise ValueError(f"{where} has invalid stream 'text'")
    elif output_type == "error":
        if not isinstance(output.get("ename"), str) or not isinstance(output.get("evalue"), str):
            raise ValueError(f"{where} has invalid 'ename'/'evalue'")
        traceback = output.get("traceback")
        if not isinstance(traceback, list) or not all(isinstance(x, str) for x in traceback):
            raise ValueError(f"{where} has invalid 'traceback'")
    elif output_type in ("execute_result", "display_data"):
        if not isinstance(output.get("data"), dict) or not isinstance(output.get("metadata"), dict):
            raise ValueError(f"{where} has invalid 'data'/'metadata'")
        if output_type == "execute_result":
            count = output.get("execution_count")
            if count is not None and (not _is_int(count) or count < 0):
                raise ValueError(f"{where} has invalid 'execution_count'")
    elif not output_type.startswith("unrecognized_"):
        raise ValueError(f"{where} has an unknown 'output_type'")


def _validate(notebook: object) -> None:
    """Reject anything that is not a structurally valid nbformat 4 document."""
    if not isinstance(notebook, dict):
        raise ValueError("Notebook must be a JSON object (dict)")
    unknown_top = set(notebook) - TOP_LEVEL_KEYS
    if unknown_top:
        raise ValueError(f"Notebook has unexpected keys: {sorted(unknown_top)}")
    if not _is_int(notebook.get("nbformat")) or notebook["nbformat"] != 4:
        raise ValueError("Notebook 'nbformat' must be 4")
    minor = notebook.get("nbformat_minor")
    if not _is_int(minor) or not 0 <= minor <= 5:
        raise ValueError("Notebook 'nbformat_minor' must be an integer between 0 and 5")
    if not isinstance(notebook.get("metadata"), dict):
        raise ValueError("Notebook 'metadata' must be an object")
    cells = notebook.get("cells")
    if not isinstance(cells, list):
        raise ValueError("Notebook has no 'cells' list")
    for index, cell in enumerate(cells):
        if not isinstance(cell, dict):
            raise ValueError(f"Cell {index} is not an object")
        cell_type = cell.get("cell_type")
        if cell_type not in CELL_TYPES:
            raise ValueError(f"Cell {index} has no valid 'cell_type'")
        unknown_cell = set(cell) - CELL_KEYS[cell_type]
        if unknown_cell:
            raise ValueError(f"Cell {index} has unexpected keys: {sorted(unknown_cell)}")
        if not _is_multiline_string(cell.get("source")):
            raise ValueError(f"Cell {index} has an invalid 'source'")
        if not isinstance(cell.get("metadata"), dict):
            raise ValueError(f"Cell {index} has an invalid 'metadata'")
        cell_id = cell.get("id")
        if minor >= 5 and not isinstance(cell_id, str):
            raise ValueError(f"Cell {index} requires a valid 'id' in nbformat 4.5+")
        if cell_id is not None and (
            not isinstance(cell_id, str) or not CELL_ID_PATTERN.fullmatch(cell_id)
        ):
            raise ValueError(f"Cell {index} has an invalid 'id'")
        if "attachments" in cell:
            attachments = cell["attachments"]
            if not isinstance(attachments, dict) or not all(
                isinstance(mime_map, dict)
                and all(_is_multiline_string(data) for data in mime_map.values())
                for mime_map in attachments.values()
            ):
                raise ValueError(f"Cell {index} has invalid 'attachments'")
        if cell_type == "code":
            # nbformat requires 'outputs', but cleaned notebooks omit it;
            # accept absence while strictly validating it when present.
            if "outputs" in cell:
                outputs = cell["outputs"]
                if not isinstance(outputs, list):
                    raise ValueError(f"Cell {index} has invalid 'outputs'")
                for out_index, output in enumerate(outputs):
                    _validate_output(output, index, out_index)
            if "execution_count" in cell:
                count = cell["execution_count"]
                if count is not None and (not _is_int(count) or count < 0):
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
            payload = handle.read(MAX_NOTEBOOK_BYTES + 1)
        if len(payload) > MAX_NOTEBOOK_BYTES:
            raise ValueError(
                f"Notebook is too large (> {MAX_NOTEBOOK_BYTES} bytes limit)"
            )
        data = json.loads(payload)
    except RecursionError as exc:
        raise ValueError("Notebook JSON is too deeply nested") from exc
    _validate(data)
    return data


def _resolve_within_root(path: Path, root: Path | None) -> Path:
    """Resolve ``path`` and enforce that the real target stays inside ``root``.

    Symlinks in the path (including the final component) are followed so that
    a symlink cannot redirect cleaning outside an allowed directory such as
    Jupyter's ``root_dir``.
    """
    real_path = path.resolve(strict=True)
    if root is not None:
        real_root = root.resolve(strict=True)
        if not real_path.is_relative_to(real_root):
            raise ValueError(
                f"Notebook {path} resolves outside the allowed root {real_root}"
            )
    return real_path


def needs_cleaning(
    path: str | os.PathLike[str],
    config: CleanConfig | None = None,
    root: str | os.PathLike[str] | None = None,
) -> bool:
    """Return ``True`` if cleaning ``path`` would change it (never writes)."""
    root_path = Path(root).resolve(strict=True) if root is not None else None
    notebook = _read(_resolve_within_root(Path(path), root_path))
    return clean_notebook(notebook, config) != notebook


def clean_file(
    path: str | os.PathLike[str],
    config: CleanConfig | None = None,
    root: str | os.PathLike[str] | None = None,
) -> bool:
    """Clean a notebook file in place.

    The file is only rewritten when something actually changed. The rewrite is
    atomic: a securely created temporary file (unpredictable name, same
    directory) is verified, given the original permissions, then replaced with
    ``os.replace``. Symlinked paths are resolved first so the real file is
    cleaned and the link preserved; when ``root`` is provided, the resolved
    target must stay within it. Concurrent replacements are detected and
    retried on the fresh content. Returns ``True`` when the file was rewritten.
    """
    root_path = Path(root).resolve(strict=True) if root is not None else None
    real_path = _resolve_within_root(Path(path), root_path)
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
            # Re-check containment: a directory component could have been
            # swapped for a symlink between the initial resolution and replace.
            if root_path is not None and not real_path.parent.resolve(
                strict=True
            ).is_relative_to(root_path):
                raise ValueError(f"{real_path} moved outside the allowed root")
            os.replace(tmp_path, real_path)
            return True
        finally:
            tmp_path.unlink(missing_ok=True)
    raise OSError(f"{real_path} kept changing while being cleaned")
