"""Configuration for the notebook cleaning engine."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CleanConfig:
    """Declares what is stripped from a notebook when it is cleaned.

    Defaults keep the notebook usable (kernel/language metadata) while
    removing everything that changes on every run: outputs, execution
    counters and volatile metadata.
    """

    strip_outputs: bool = True
    """Remove every cell output (streams, images, errors, ...)."""

    reset_execution_counts: bool = True
    """Set ``execution_count`` to ``None`` instead of keeping run numbers."""

    keep_cell_metadata: frozenset[str] = frozenset({"tags"})
    """Cell metadata keys kept; every other key is dropped."""

    keep_notebook_metadata: frozenset[str] = frozenset({"kernelspec", "language_info"})
    """Notebook-level metadata keys kept; every other key is dropped."""
