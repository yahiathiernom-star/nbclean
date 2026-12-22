# nbclean

Automatically clean Jupyter notebooks when they are saved.

`nbclean` removes cell outputs, resets execution counters and drops volatile
metadata the moment you save a notebook in Jupyter Notebook or JupyterLab.
Your source code, Markdown and attachments are preserved, and already-clean
notebooks are never rewritten.

## Why

Notebooks saved with outputs are noisy: huge diffs, binary blobs in Git,
stale results that no longer match the code. `nbclean` keeps them clean
without you running anything manually.

## Installation

Requires Python 3.10+. The package is not published on PyPI yet:

```bash
git clone https://github.com/yahiathiernom-star/nbclean.git
cd nbclean
pip install ".[jupyter]"
```

Once installed in the same environment as Jupyter, the extension is
auto-enabled through a config file shipped with the package. Restart Jupyter
and every notebook save is cleaned.

Check that the server sees it:

```bash
jupyter server extension list
# ... nbclean  enabled
```

> Note: editable installs (`pip install -e .`) do not copy the auto-enable
> config file. Use a regular `pip install .` (or copy
> `jupyter-config/jupyter_server_config.d/nbclean.json` into your
> `$PREFIX/etc/jupyter/jupyter_server_config.d/`).

### Compatibility

- Jupyter Notebook 7+ ✅ (tested end-to-end: save via the contents API)
- JupyterLab 4.x ✅ (same Jupyter Server extension, tested end-to-end)
- Classic Notebook 6 ❌ (not supported)

## Quick start

Just save a notebook in Jupyter. To clean existing files by hand:

```bash
nbclean notebook.ipynb              # clean in place
nbclean --check notebook.ipynb      # exit 1 if it would change (CI)
```

## What gets removed

| Item | Default |
| --- | --- |
| Cell outputs (streams, images, errors, ...) | removed |
| `execution_count` | reset to `null` |
| Cell metadata | only `tags` kept |
| Notebook metadata | only `kernelspec` and `language_info` kept |
| Widgets state (`metadata.widgets`) | removed by default (kept with a custom `CleanConfig`) |
| Sources, Markdown, attachments | preserved |

Already-clean notebooks are never rewritten: `clean_file` compares the parsed
content and leaves the bytes (and mtime) untouched when there is nothing to do.

### Error handling

- Malformed JSON, non-notebook JSON or undecodable files raise `ValueError`
  (`UnicodeDecodeError`, a `ValueError` subclass) from the Python API.
- The Jupyter hook logs a cleaning failure and never breaks a notebook save.
- The CLI reports per-file errors and exits with code `2`.

Customise with `CleanConfig`:

```python
from nbclean import CleanConfig, clean_notebook

config = CleanConfig(strip_outputs=False)
cleaned = clean_notebook(notebook_dict, config)
```

## Python API

```python
from nbclean import clean_file, clean_notebook, needs_cleaning

clean_notebook(nb: dict) -> dict     # returns a cleaned copy, never mutates
clean_file(path) -> bool             # cleans in place, True if rewritten
needs_cleaning(path) -> bool         # dry-run check, never writes
```

## How it works

- A **Jupyter Server** extension attaches a `post_save_hook` to the contents
  manager. Jupyter Server powers Notebook 7+ and JupyterLab, so both get the
  same behaviour.
- The hook reads the file that was just written, cleans it and atomically
  rewrites it only when needed.
- Any pre-existing post-save hook is chained, not replaced.
- A cleaning error is logged and never breaks the save.

## Development

```bash
git clone https://github.com/yahiathiernom-star/nbclean.git
cd nbclean
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest
```

## Contributing

Contributions are welcome. Open an issue first, keep commits in Conventional
Commit style, and make sure `ruff check` and `pytest` pass before opening a
pull request.

## License

MIT © 2026 Yahia Thierno Maiga
