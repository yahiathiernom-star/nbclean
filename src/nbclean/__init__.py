"""nbclean: automatically clean Jupyter notebooks when they are saved."""

from nbclean.cleaner import clean_file, clean_notebook, needs_cleaning
from nbclean.config import CleanConfig

__all__ = ["CleanConfig", "clean_file", "clean_notebook", "needs_cleaning"]

try:
    from importlib.metadata import version as _dist_version

    __version__ = _dist_version("notebook-autoclean")
except Exception:  # pragma: no cover - source checkout without installed metadata
    __version__ = "0.1.1"
