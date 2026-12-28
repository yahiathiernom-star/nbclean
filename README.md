# nbclean

[![PyPI version](https://img.shields.io/pypi/v/notebook-autoclean.svg)](https://pypi.org/project/notebook-autoclean/)
[![Python versions](https://img.shields.io/pypi/pyversions/notebook-autoclean.svg)](https://pypi.org/project/notebook-autoclean/)
[![License: MIT](https://img.shields.io/pypi/l/notebook-autoclean.svg)](https://github.com/yahiathiernom-star/nbclean/blob/main/LICENSE)
[![CI](https://github.com/yahiathiernom-star/nbclean/actions/workflows/ci.yml/badge.svg)](https://github.com/yahiathiernom-star/nbclean/actions/workflows/ci.yml)

Automatically clean Jupyter notebooks when they are saved (current release: **0.1.2**).

- PyPI distribution: **[`notebook-autoclean`](https://pypi.org/project/notebook-autoclean/)**
- Python import: **`nbclean`**
- GitHub repository: [yahiathiernom-star/nbclean](https://github.com/yahiathiernom-star/nbclean)
- Documentation: [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md)

`nbclean` removes cell outputs, resets execution counters and drops volatile
metadata the moment you save a notebook in Jupyter Notebook or JupyterLab.
Your source code, Markdown and attachments are preserved, and already-clean
notebooks are never rewritten.

## Why

Notebooks saved with outputs are noisy: huge diffs, binary blobs in Git,
stale results that no longer match the code. `nbclean` keeps them clean
without you running anything manually.

## Installation

Requires Python 3.10+.

```bash
pip install notebook-autoclean
# or pin the current release:
pip install notebook-autoclean==0.1.2
```

Install it in the same Python environment that runs Jupyter. From a clone of
the repository (development):

```bash
git clone https://github.com/yahiathiernom-star/nbclean.git
cd nbclean
pip install ".[jupyter]"
```

### Automatic activation

The package ships a Jupyter Server config file
(`jupyter_server_config.d/nbclean.json`). A regular pip install copies it into
the environment's `etc/jupyter` directory, so the extension is enabled
automatically: no command to run, nothing to configure. Restart Jupyter once
after installation and every notebook save is cleaned.

Check that it is active:

```bash
nbclean --status
# nbclean 0.1.2
# jupyter_server: installed
# config: /…/etc/jupyter/jupyter_server_config.d/nbclean.json (enabled)
# active: yes

jupyter server extension list
# ... nbclean.server_extension  OK
```

> Note: editable installs (`pip install -e .`) do not copy the auto-enable
> config file. Run `nbclean --install-config` once (or use
> `nbclean --install-config --user` to write to `~/.jupyter`), then restart
> Jupyter.

### Editable installs

```bash
pip install -e ".[dev]"
nbclean --install-config   # copies the config into this environment
nbclean --status           # should print: active: yes
```

### Compatibility

- **Python**: `>=3.10` (declared in `pyproject.toml`; CI runs on 3.10, 3.11 and
  3.12; end-to-end save tests also verified on Python 3.15.3).
- **Jupyter Server**: `>=2.0` (optional `[jupyter]` extra; verified on 2.21.3).
- **Jupyter Notebook 7+** ✅ (verified end-to-end on Notebook 7.7.0 via the
  contents API: `PUT /api/contents/...`).
- **JupyterLab 4.x** ✅ (same Jupyter Server extension; verified end-to-end on
  JupyterLab 4.7.0).
- **Classic Notebook 6** ❌ (not supported).
- No mandatory runtime dependencies; `nbclean` uses only the Python standard
  library at runtime.

## Quick start

Just save a notebook in Jupyter. To clean existing files by hand:

```bash
nbclean notebook.ipynb              # clean in place
nbclean --check notebook.ipynb      # exit 1 if it would change (CI)
nbclean --status                   # is nbclean enabled for Jupyter?
nbclean --install-config           # (re)install the auto-enable config
nbclean --install-config --user    # ...into ~/.jupyter instead
nbclean --version                  # show the installed version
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

`CleanConfig` options (all optional, frozen dataclass):

| Option | Default | Effect |
| --- | --- | --- |
| `strip_outputs` | `True` | Remove all cell outputs |
| `reset_execution_counts` | `True` | Set every `execution_count` to `None` |
| `keep_cell_metadata` | `{"tags"}` | Cell metadata keys preserved |
| `keep_notebook_metadata` | `{"kernelspec", "language_info"}` | Notebook metadata keys preserved |

Notebooks larger than `MAX_NOTEBOOK_BYTES` (100 MB) or with malformed
nbformat 4 structure are rejected with `ValueError`.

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

## Troubleshooting

- **`nbclean --status` says `active: no`** → run `nbclean --install-config`
  (editable installs), or reinstall with `pip install .`, then restart
  Jupyter.
- **`jupyter server extension list` does not show nbclean** → Jupyter is not
  using the same Python environment: install nbclean in the environment that
  runs Jupyter (`pip install .` with the Jupyter interpreter).
- **Notebooks are still saved with outputs** → restart the Jupyter server
  after installing; the config is read at startup.
- **Classic Notebook 6** is not supported; use Notebook 7+ or JupyterLab.
- **Widgets disappear** → expected by default (widget state is volatile
  metadata); keep it with a custom `CleanConfig(keep_notebook_metadata=...)`.
- **A save failed with an nbclean error** → cleaning errors are logged and
  never break a save, but a pre-existing post-save hook keeps its own
  behaviour (including its errors).

## Development

```bash
git clone https://github.com/yahiathiernom-star/nbclean.git
cd nbclean
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest                       # 98 tests
pip install pip-audit && pip-audit
python -m build
python -m twine check dist/*
```

Pull requests must pass the CI workflows (`.github/workflows/ci.yml`). See
[SECURITY.md](SECURITY.md) for the threat model and
[CHANGELOG.md](CHANGELOG.md) for release history.

## Security

Notebooks are treated as untrusted input: size-capped and structurally
validated before cleaning, atomic writes through securely created temporary
files, explicit symlink handling and a Jupyter hook that never breaks a save.
See [SECURITY.md](SECURITY.md) for the threat model, the hardening details and
how to report a vulnerability privately.

## Contributing

Contributions are welcome. Open an issue first, keep commits in Conventional
Commit style, and make sure `ruff check` and `pytest` pass before opening a
pull request.

## License

MIT © 2026 Yahia Thierno Maiga
