"""Jupyter Server extension wiring nbclean into notebook saves.

Jupyter Server powers Jupyter Notebook 7+ and JupyterLab, so enabling this
extension covers both frontends. It is auto-enabled on install through the
``jupyter_server_config.d`` JSON shipped with the package.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _jupyter_server_extension_points() -> list[dict[str, str]]:
    """Declare the extension entry point to Jupyter Server."""
    return [{"module": "nbclean.server_extension"}]


def _load_jupyter_server_extension(serverapp: Any) -> None:
    """Attach (and chain onto) the contents manager post-save hook."""
    from nbclean.hook import post_save_hook

    contents_manager = serverapp.contents_manager
    previous = contents_manager.post_save_hook

    def chained_hook(
        model: dict[str, Any], os_path: str, contents_manager: Any, **kwargs: Any
    ) -> None:
        # The previous hook keeps its exact semantics (even its errors
        # propagate to Jupyter as before), but cleaning always runs.
        try:
            if callable(previous):
                previous(
                    model=model, os_path=os_path, contents_manager=contents_manager, **kwargs
                )
        finally:
            post_save_hook(
                model=model, os_path=os_path, contents_manager=contents_manager, **kwargs
            )

    contents_manager.post_save_hook = chained_hook
    log = getattr(serverapp, "log", logger)
    log.info("nbclean: automatic notebook cleaning enabled on save")
    # Debug: log the chained hook reference
    logger.debug("nbclean: chained_hook registered: %s", chained_hook)
