"""Tests for config discovery, status reporting and config installation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from nbclean.cli import main
from nbclean.install import (
    CONFIG_DIR_NAME,
    CONFIG_FILE_NAME,
    config_files,
    install_config,
    is_enabled,
    jupyter_config_dirs,
    packaged_config,
    status,
)


@pytest.fixture()
def config_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolated Jupyter config dir for the current test."""
    home = tmp_path / "jupyter-config"
    home.mkdir()
    monkeypatch.setenv("JUPYTER_CONFIG_DIR", str(home))
    # Hide any real config installed in this environment's prefix.
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "prefix"))
    return home


def write_config(home: Path, enabled: bool = True) -> Path:
    target_dir = home / CONFIG_DIR_NAME
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / CONFIG_FILE_NAME
    path.write_text(
        json.dumps({"ServerApp": {"jpserver_extensions": {"nbclean.server_extension": enabled}}}),
        encoding="utf-8",
    )
    return path


def test_env_config_dir_has_priority(config_home: Path) -> None:
    assert jupyter_config_dirs()[0] == config_home


def test_config_files_empty_without_config(config_home: Path) -> None:
    assert config_files() == []


def test_is_enabled_reads_the_extension_flag(config_home: Path) -> None:
    path = write_config(config_home, enabled=True)
    assert is_enabled(path) is True
    assert is_enabled(write_config(config_home, enabled=False)) is False
    broken = config_home / CONFIG_DIR_NAME / "broken.json"
    broken.write_text("{oops", encoding="utf-8")
    assert is_enabled(broken) is False


def test_status_reports_active(config_home: Path) -> None:
    assert status().active is False
    write_config(config_home)
    current = status()
    assert current.active is True
    assert isinstance(current.jupyter_server_installed, bool)


def test_install_config_user_is_idempotent(config_home: Path) -> None:
    target = install_config(user=True)
    assert target == config_home / CONFIG_DIR_NAME / CONFIG_FILE_NAME
    assert target.read_text(encoding="utf-8") == packaged_config()
    first_mtime = target.stat().st_mtime_ns
    assert install_config(user=True) == target
    assert target.stat().st_mtime_ns == first_mtime


def test_install_config_defaults_to_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "prefix"))
    monkeypatch.delenv("JUPYTER_CONFIG_DIR", raising=False)
    target = install_config()
    assert target == tmp_path / "prefix" / "etc" / "jupyter" / CONFIG_DIR_NAME / CONFIG_FILE_NAME
    assert is_enabled(target) is True


def test_cli_install_config_and_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "prefix"))
    monkeypatch.setenv("JUPYTER_CONFIG_DIR", str(tmp_path / "empty"))
    assert main(["--status"]) == 1
    assert "active: no" in capsys.readouterr().out
    assert main(["--install-config"]) == 0
    assert "config installed" in capsys.readouterr().out
    # --install-config targets the environment prefix...
    assert is_enabled(tmp_path / "prefix" / "etc" / "jupyter" / CONFIG_DIR_NAME / CONFIG_FILE_NAME)
    # ...so the status (which checks the env dir + sys.prefix config dirs) is active
    assert main(["--status"]) == 0
    assert "active: yes" in capsys.readouterr().out


def test_cli_requires_paths_or_action() -> None:
    with pytest.raises(SystemExit):
        main([])


@pytest.mark.parametrize(
    "payload",
    [
        "[]",
        '"text"',
        "null",
        '{"ServerApp": "oops"}',
        '{"ServerApp": []}',
        '{"ServerApp": {"jpserver_extensions": []}}',
        '{"ServerApp": {"jpserver_extensions": "oops"}}',
        '{"ServerApp": {"jpserver_extensions": {"nbclean.server_extension": "true"}}}',
        '{"ServerApp": {"jpserver_extensions": {"nbclean.server_extension": 1}}}',
    ],
)
def test_is_enabled_handles_malformed_config(
    config_home: Path, payload: str
) -> None:
    """F-5: malformed config must return False, never raise."""
    path = config_home / CONFIG_DIR_NAME / "weird.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")
    assert is_enabled(path) is False
