"""Shared fixtures: a small dirty notebook and file helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest


def make_notebook() -> dict[str, Any]:
    """Build a small notebook with outputs, counters and volatile metadata."""
    return {
        "cells": [
            {
                "cell_type": "markdown",
                "id": "md-1",
                "metadata": {"collapsed": False},
                "source": ["# Demo\n", "Some *markdown*."],
            },
            {
                "cell_type": "code",
                "execution_count": 3,
                "id": "code-1",
                "metadata": {"collapsed": False, "tags": ["keep-me"]},
                "outputs": [
                    {"name": "stdout", "output_type": "stream", "text": ["hello\n"]},
                    {
                        "data": {"text/plain": ["42"]},
                        "execution_count": 3,
                        "metadata": {},
                        "output_type": "execute_result",
                    },
                ],
                "source": ["print('hello')"],
            },
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12.0"},
            "widgets": {"application/vnd.jupyter.widget-state+json": {"state": {}}},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


@pytest.fixture()
def dirty_notebook() -> dict[str, Any]:
    """A fresh dirty notebook for each test."""
    return make_notebook()


@pytest.fixture()
def dirty_file(tmp_path: Path) -> Path:
    """A dirty notebook written to disk."""
    path = tmp_path / "dirty.ipynb"
    path.write_text(json.dumps(make_notebook()), encoding="utf-8")
    return path


@pytest.fixture()
def clean_notebook_path(tmp_path: Path) -> Path:
    """An already-clean notebook written to disk."""
    from nbclean.cleaner import clean_notebook

    path = tmp_path / "clean.ipynb"
    path.write_text(json.dumps(clean_notebook(make_notebook())), encoding="utf-8")
    return path
