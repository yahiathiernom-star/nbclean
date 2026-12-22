"""nbclean: automatically clean Jupyter notebooks when they are saved."""

from nbclean.cleaner import clean_file, clean_notebook, needs_cleaning
from nbclean.config import CleanConfig

__all__ = ["CleanConfig", "clean_file", "clean_notebook", "needs_cleaning"]
__version__ = "0.1.0"
