"""Tests for the Jupyter Server extension wiring."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from nbclean.server_extension import (
    _jupyter_server_extension_points,
    _load_jupyter_server_extension,
)


def make_serverapp(previous_hook: Any = None) -> Any:
    contents_manager = SimpleNamespace(post_save_hook=previous_hook)
    log = SimpleNamespace(info=lambda *a, **k: None)
    return SimpleNamespace(contents_manager=contents_manager, log=log)


def test_extension_points() -> None:
    assert _jupyter_server_extension_points() == [{"module": "nbclean.server_extension"}]


def test_load_installs_hook() -> None:
    serverapp = make_serverapp()
    _load_jupyter_server_extension(serverapp)
    assert callable(serverapp.contents_manager.post_save_hook)


def test_hook_cleans_saved_notebook(dirty_file: Path) -> None:
    serverapp = make_serverapp()
    _load_jupyter_server_extension(serverapp)
    serverapp.contents_manager.post_save_hook(
        model={"type": "notebook"},
        os_path=str(dirty_file),
        contents_manager=serverapp.contents_manager,
    )
    saved = json.loads(dirty_file.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][1]


def test_previous_hook_is_chained(dirty_file: Path) -> None:
    calls: list[str] = []

    def previous_hook(
        model: dict[str, Any], os_path: str, contents_manager: Any, **kwargs: Any
    ) -> None:
        calls.append(os_path)

    serverapp = make_serverapp(previous_hook)
    _load_jupyter_server_extension(serverapp)
    serverapp.contents_manager.post_save_hook(
        model={"type": "notebook"},
        os_path=str(dirty_file),
        contents_manager=serverapp.contents_manager,
    )
    assert calls == [str(dirty_file)]
    saved = json.loads(dirty_file.read_text(encoding="utf-8"))
    assert "outputs" not in saved["cells"][1]
