"""Jupyter contents-manager hook: clean a notebook right after it is saved."""

from __future__ import annotations

import logging
from typing import Any

from nbclean.cleaner import clean_file

logger = logging.getLogger(__name__)


def post_save_hook(
    model: dict[str, Any],
    os_path: str,
    contents_manager: Any = None,
    **kwargs: Any,
) -> None:
    """Clean the notebook that was just written to ``os_path``.

    Jupyter calls post-save hooks as
    ``hook(os_path=..., model=..., contents_manager=...)``; non-notebook
    saves are ignored. Cleaning failures are logged, never raised, so a
    save can never be broken by nbclean.
    """
    is_notebook = isinstance(model, dict) and model.get("type") == "notebook"
    logger.debug("nbclean hook invoked: os_path=%s", os_path)
    if not is_notebook:
        logger.debug("nbclean:post_save_hook skipping: not a notebook model")
        return
    if not str(os_path).endswith(".ipynb"):
        logger.debug("nbclean:post_save_hook skipping: not a .ipynb path")
        return
    root = getattr(contents_manager, "root_dir", None) if contents_manager is not None else None
    try:
        rewritten = clean_file(os_path, root=root)
    except Exception:  # noqa: BLE001 - a hook must never break a save
        logger.exception("nbclean could not clean %s", os_path)
        return
    if rewritten:
        logger.debug("nbclean cleaned %s", os_path)
