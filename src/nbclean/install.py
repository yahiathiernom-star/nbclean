"""Locating, checking and installing the Jupyter Server extension config.

Normal installs (`pip install nbclean`) drop the auto-enable JSON into
``$PREFIX/etc/jupyter/jupyter_server_config.d``. Editable installs skip
data-files, so this module can detect the situation and copy the same config
on demand (``nbclean --install-config``).
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from importlib import resources
from importlib.util import find_spec
from pathlib import Path

CONFIG_DIR_NAME = "jupyter_server_config.d"
CONFIG_FILE_NAME = "nbclean.json"
EXTENSION_KEY = "nbclean.server_extension"


def packaged_config() -> str:
    """Return the auto-enable JSON shipped with the package."""
    return (resources.files("nbclean") / "data" / CONFIG_FILE_NAME).read_text(encoding="utf-8")


def jupyter_config_dirs() -> list[Path]:
    """Likely Jupyter config directories, highest priority first.

    Mirrors jupyter_core.paths.jupyter_config_path without depending on it:
    JUPYTER_CONFIG_DIR, the user dir, then the environment/system prefixes.
    """
    dirs: list[Path] = []
    env_dir = os.environ.get("JUPYTER_CONFIG_DIR")
    if env_dir:
        dirs.append(Path(env_dir))
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        program_data = os.environ.get("PROGRAMDATA")
        if appdata:
            dirs.append(Path(appdata) / "jupyter")
        dirs.append(Path(sys.prefix) / "etc" / "jupyter")
        if program_data:
            dirs.append(Path(program_data) / "jupyter")
    else:
        dirs.append(Path.home() / ".jupyter")
        dirs.append(Path(sys.prefix) / "etc" / "jupyter")
        dirs.append(Path("/usr/local/etc/jupyter"))
        dirs.append(Path("/etc/jupyter"))
    unique: list[Path] = []
    for directory in dirs:
        if directory not in unique:
            unique.append(directory)
    return unique


def config_files() -> list[Path]:
    """Existing nbclean config files in the Jupyter config dirs."""
    return [
        directory / CONFIG_DIR_NAME / CONFIG_FILE_NAME
        for directory in jupyter_config_dirs()
        if (directory / CONFIG_DIR_NAME / CONFIG_FILE_NAME).is_file()
    ]


def is_enabled(path: Path) -> bool:
    """True if the config file enables the nbclean extension."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    extensions = data.get("ServerApp", {}).get("jpserver_extensions", {})
    return bool(extensions.get(EXTENSION_KEY))


@dataclass(frozen=True)
class InstallStatus:
    """Snapshot of the nbclean installation in this environment."""

    version: str
    jupyter_server_installed: bool
    config_files: tuple[tuple[Path, bool], ...]

    @property
    def active(self) -> bool:
        return any(enabled for _, enabled in self.config_files)


def status() -> InstallStatus:
    """Inspect whether nbclean is installed and enabled for Jupyter."""
    from nbclean import __version__

    return InstallStatus(
        version=__version__,
        jupyter_server_installed=find_spec("jupyter_server") is not None,
        config_files=tuple((path, is_enabled(path)) for path in config_files()),
    )


def install_config(user: bool = False) -> Path:
    """Copy the auto-enable config where Jupyter will read it.

    Defaults to the current environment (``sys.prefix``); ``user=True``
    targets the user config dir (``$JUPYTER_CONFIG_DIR`` or ``~/.jupyter``).
    Returns the written path. Idempotent.
    """
    base = (Path(os.environ.get("JUPYTER_CONFIG_DIR") or Path.home() / ".jupyter")
            if user else Path(sys.prefix) / "etc" / "jupyter")
    target_dir = base / CONFIG_DIR_NAME
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / CONFIG_FILE_NAME
    payload = packaged_config()
    if target.is_file() and target.read_text(encoding="utf-8") == payload:
        return target
    target.write_text(payload, encoding="utf-8")
    return target
