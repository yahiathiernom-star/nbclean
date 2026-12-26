# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | ✅ |

## Reporting a vulnerability

Please report security issues **privately**: use the
[GitHub Security Advisory form](https://github.com/yahiathiernom-star/nbclean/security/advisories/new)
or email yahiathiernom@gmail.com. Do not open a public issue before a fix is
available. We aim to acknowledge reports within 72 hours.

## Threat model and hardening

Notebooks are treated as untrusted input:

- Notebook JSON is size-capped and structurally validated before cleaning;
  malformed notebooks are rejected with `ValueError`.
- Cleaning writes to a securely created temporary file (unpredictable name,
  same directory), verifies the payload parses back, preserves the original
  file permissions, then atomically replaces the file (`os.replace`).
- Symlinked notebook paths are resolved, so the real file is cleaned and the
  link is preserved. When called from Jupyter, cleaning is strictly confined
  to the contents manager's `root_dir`: the resolved target (and its parent
  directory, re-checked just before replacement) must stay inside that root.
  Config installation replaces a symlink instead of following it.
- The Jupyter post-save hook only touches `.ipynb` files reported as
  notebooks by the contents manager, chains any existing hook, and never lets
  a cleaning error break a save.
- nbclean has no mandatory dependencies, performs no network access at
  runtime and executes no notebook content.

Supply chain:

- CI runs with no default `GITHUB_TOKEN` permissions (`permissions: {}`),
  grants only `contents: read` per job, pins all actions to commit SHAs,
  disables persisted checkout credentials, and audits dependencies with a
  pinned `pip-audit`. Dependabot keeps GitHub Actions and Python dependencies
  current.
- No mandatory runtime dependencies; dev tooling versions have minimum
  bounds in `pyproject.toml` and CI pins its audit tool (no lockfile).
- Versions 0.1.0 and 0.1.1 were published to PyPI with a long-lived API token
  and have no OIDC provenance attestations. `.github/workflows/publish.yml`
  is prepared for **PyPI Trusted Publishing (OIDC)**; to activate it, the
  project owner must register the GitHub publisher on PyPI
  (`notebook-autoclean`, owner `yahiathiernom-star`, repo `nbclean`,
  workflow `publish.yml`, environment `pypi`) and create the `pypi`
  environment in GitHub. Until then, that workflow is not usable and API
  tokens should be rotated/limited.

## Known limitations

- **Local TOCTOU**: a local attacker with write access to the notebook
  directory (or an ancestor directory) can still race the read → write →
  replace sequence. nbclean mitigates this by checking the target inode before
  `os.replace`, retrying up to 3 times, and re-checking containment inside
  `root_dir`, but Python cannot eliminate local filesystem races entirely.
  In particular, a world-writable source file (`0o666`) causes its temporary
  replacement file to inherit those permissions for a short window before
  `os.replace`; the round-trip verification catches content tampering before
  replacement but not a last-instant swap after that check.
- **Concurrency coverage**: tested with 8 threads and 4 separate processes on
  the same file; multi-host filesystems (NFS) and adversarial local attackers
  are not covered by the test suite.
- **Direct CLI / Python API calls**: `root` confinement applies to Jupyter
  saves (`root_dir`). Direct `nbclean <path>` or `clean_file(path)` calls do
  not set a root and will clean the resolved symlink target.
- Notebook *content* is preserved as-is: cleaning does not sanitize malicious
  cell sources (executing a notebook is Jupyter's job, not nbclean's).
