"""Security regression tests: symlinks, temp collisions, validation, atomicity."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from nbclean import cleaner
from nbclean.cleaner import clean_file, clean_notebook, needs_cleaning
from nbclean.cli import main
from nbclean.install import CONFIG_DIR_NAME, CONFIG_FILE_NAME, install_config, packaged_config


def make_notebook() -> dict[str, Any]:
    return {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": 2,
                "metadata": {"collapsed": False},
                "outputs": [{"name": "stdout", "output_type": "stream", "text": ["hi\n"]}],
                "source": ["print('hi')"],
            }
        ],
        "metadata": {"kernelspec": {"name": "python3"}, "widgets": {"state": {}}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def write_notebook(path: Path) -> Path:
    path.write_text(json.dumps(make_notebook()), encoding="utf-8")
    return path


def leftovers(directory: Path) -> list[str]:
    return [entry.name for entry in directory.iterdir() if "nbclean-tmp" in entry.name]


def test_precreated_temp_symlink_is_not_followed(tmp_path: Path) -> None:
    notebook = write_notebook(tmp_path / "nb.ipynb")
    victim = tmp_path / "victim.txt"
    victim.write_text("do not touch", encoding="utf-8")
    # Attacker predicts the old temp name and points it at a victim file.
    (tmp_path / "nb.ipynb.nbclean-tmp").symlink_to(victim)
    assert clean_file(notebook) is True
    assert victim.read_text(encoding="utf-8") == "do not touch"
    assert "outputs" not in json.loads(notebook.read_text(encoding="utf-8"))["cells"][0]


def test_notebook_symlink_target_is_cleaned_and_link_preserved(tmp_path: Path) -> None:
    target = write_notebook(tmp_path / "real.ipynb")
    link = tmp_path / "link.ipynb"
    link.symlink_to(target)
    assert clean_file(link) is True
    assert link.is_symlink()
    assert "outputs" not in json.loads(target.read_text(encoding="utf-8"))["cells"][0]


def test_broken_symlink_raises_file_not_found(tmp_path: Path) -> None:
    link = tmp_path / "broken.ipynb"
    link.symlink_to(tmp_path / "missing.ipynb")
    with pytest.raises(FileNotFoundError):
        clean_file(link)


def test_concurrent_cleans_do_not_corrupt(tmp_path: Path) -> None:
    notebook = write_notebook(tmp_path / "nb.ipynb")
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: clean_file(notebook), range(8)))
    assert all(result in (True, False) for result in results)
    saved = json.loads(notebook.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][0]
    assert leftovers(tmp_path) == []


def test_failed_replace_keeps_original_and_cleans_temp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notebook = write_notebook(tmp_path / "nb.ipynb")
    before = notebook.read_bytes()

    def fail_replace(src: Any, dst: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(cleaner.os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        clean_file(notebook)
    assert notebook.read_bytes() == before
    assert leftovers(tmp_path) == []


@pytest.mark.parametrize(
    "notebook",
    [
        {"cells": [42]},
        {"cells": [{"cell_type": "", "source": []}]},
        {"cells": [{"cell_type": "code", "source": 42}]},
        {"cells": [{"cell_type": "code", "source": ["ok", 1]}]},
        {"cells": [{"cell_type": "code", "source": [], "outputs": "nope"}]},
        {"cells": [{"cell_type": "code", "source": [], "execution_count": "1"}]},
        {"cells": [{"cell_type": "code", "source": [], "metadata": []}]},
        {"cells": [], "metadata": []},
    ],
)
def test_malformed_cells_are_rejected(notebook: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        clean_notebook(notebook)


def test_malformed_notebook_is_not_modified(tmp_path: Path) -> None:
    path = tmp_path / "bad.ipynb"
    path.write_text(json.dumps({"cells": [42]}), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(ValueError):
        clean_file(path)
    assert path.read_bytes() == before


def test_oversized_notebook_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cleaner, "MAX_NOTEBOOK_BYTES", 16)
    path = write_notebook(tmp_path / "big.ipynb")
    with pytest.raises(ValueError, match="too large"):
        clean_file(path)


def test_deeply_nested_json_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "deep.ipynb"
    depth = 100_000
    path.write_text('{"cells": ' + "[" * depth + "]" * depth + "}", encoding="utf-8")
    with pytest.raises(ValueError):
        clean_file(path)


def test_directory_with_ipynb_suffix_is_rejected(tmp_path: Path) -> None:
    directory = tmp_path / "dir.ipynb"
    directory.mkdir()
    with pytest.raises(OSError):
        clean_file(directory)


def test_cli_refuses_non_notebook_paths(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "data.json"
    path.write_text(json.dumps(make_notebook()), encoding="utf-8")
    before = path.read_bytes()
    assert main([str(path)]) == 2
    assert "not a notebook" in capsys.readouterr().err
    assert path.read_bytes() == before


def test_install_config_replaces_symlink_not_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_home = tmp_path / "jupyter"
    (config_home / CONFIG_DIR_NAME).mkdir(parents=True)
    monkeypatch.setenv("JUPYTER_CONFIG_DIR", str(config_home))
    victim = tmp_path / "victim.txt"
    victim.write_text("do not touch", encoding="utf-8")
    target = config_home / CONFIG_DIR_NAME / CONFIG_FILE_NAME
    target.symlink_to(victim)
    written = install_config(user=True)
    assert written == target
    assert victim.read_text(encoding="utf-8") == "do not touch"
    assert not target.is_symlink()
    assert target.read_text(encoding="utf-8") == packaged_config()


def test_no_temporary_files_leak_after_success(tmp_path: Path) -> None:
    notebook = write_notebook(tmp_path / "nb.ipynb")
    assert clean_file(notebook) is True
    assert leftovers(tmp_path) == []
    assert os.listdir(tmp_path) == ["nb.ipynb"]


def test_symlink_outside_jupyter_root_is_refused(tmp_path: Path) -> None:
    """F-2: a .ipynb symlink in Jupyter root must not modify an outside file."""
    from types import SimpleNamespace

    from nbclean.hook import post_save_hook

    root = tmp_path / "jupyter_root"
    root.mkdir()
    outside = write_notebook(tmp_path / "outside.ipynb")
    before = outside.read_bytes()
    link = root / "link.ipynb"
    link.symlink_to(outside)
    contents_manager = SimpleNamespace(root_dir=str(root))

    post_save_hook(model={"type": "notebook"}, os_path=str(link), contents_manager=contents_manager)
    assert outside.read_bytes() == before
    with pytest.raises(ValueError, match="outside the allowed root"):
        clean_file(link, root=root)
    assert outside.read_bytes() == before
    with pytest.raises(ValueError, match="outside the allowed root"):
        needs_cleaning(link, root=root)


def test_directory_symlink_outside_root_is_refused(tmp_path: Path) -> None:
    """F-2: a symlinked subdirectory escaping root is also refused."""
    root = tmp_path / "jupyter_root"
    root.mkdir()
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    outside = write_notebook(outside_dir / "nb.ipynb")
    before = outside.read_bytes()
    (root / "sub").symlink_to(outside_dir, target_is_directory=True)
    with pytest.raises(ValueError, match="outside the allowed root"):
        clean_file(root / "sub" / "nb.ipynb", root=root)
    assert outside.read_bytes() == before


def test_symlink_inside_root_is_cleaned(tmp_path: Path) -> None:
    """F-2: legitimate symlinks whose target stays inside root still work."""
    from types import SimpleNamespace

    from nbclean.hook import post_save_hook

    root = tmp_path / "jupyter_root"
    root.mkdir()
    target = write_notebook(root / "real.ipynb")
    link = root / "link.ipynb"
    link.symlink_to(target)
    contents_manager = SimpleNamespace(root_dir=str(root))

    post_save_hook(model={"type": "notebook"}, os_path=str(link), contents_manager=contents_manager)
    assert link.is_symlink()
    assert "outputs" not in json.loads(target.read_text(encoding="utf-8"))["cells"][0]
