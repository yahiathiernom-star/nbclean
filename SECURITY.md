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
  link is preserved. Config installation replaces a symlink instead of
  following it.
- The Jupyter post-save hook only touches `.ipynb` files reported as
  notebooks by the contents manager, chains any existing hook, and never lets
  a cleaning error break a save.
- nbclean has no mandatory dependencies, performs no network access at
  runtime and executes no notebook content.

Supply chain:

- CI runs with read-only repository permissions and audits dependencies with
  `pip-audit`; Dependabot keeps GitHub Actions and Python dependencies
  current.
- When PyPI publishing is set up, use Trusted Publishing (OIDC) instead of
  long-lived API tokens.

## Known limitations

- A local attacker with write access to the notebook directory could still
  race the read/replace window (TOCTOU); nbclean aborts if the target inode
  changed, but local filesystem races cannot be fully eliminated in Python.
- Notebook *content* is preserved as-is: cleaning does not sanitize malicious
  cell sources (executing a notebook is Jupyter's job, not nbclean's).
