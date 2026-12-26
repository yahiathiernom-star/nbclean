"""Package metadata consistency tests."""

from __future__ import annotations

import re
from importlib.metadata import version as dist_version
from pathlib import Path

import nbclean

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def _pyproject_version() -> str:
    """Read [project].version without requiring tomllib on Python 3.10."""
    try:
        import tomllib
    except ImportError:  # Python 3.10
        match = re.search(r"^version\s*=\s*\"([^\"]+)\"", PYPROJECT.read_text(), re.MULTILINE)
        assert match is not None
        return match.group(1)
    return str(tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"])


def test_version_matches_pyproject_and_distribution() -> None:
    """F-4: nbclean.__version__, pyproject.toml and installed metadata agree."""
    expected = _pyproject_version()
    assert nbclean.__version__ == expected
    assert dist_version("notebook-autoclean") == expected
