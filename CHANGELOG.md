# Changelog

All notable changes to `notebook-autoclean` (import name: `nbclean`) are documented here.

## 0.1.2

Security audit follow-up (findings F-1 to F-8), supply-chain hardening and
release automation. Published to PyPI via GitHub Actions Trusted Publishing
(OIDC) with PEP 740 provenance attestations for both distributions.

### Fixed
- **F-2**: confine notebook cleaning to the Jupyter contents manager's `root_dir`
  when resolving symlinks; re-check containment before `os.replace` so an
  in-root `.ipynb` symlink can no longer redirect cleaning outside the root
  (`clean_file`/`needs_cleaning` gained an optional `root` argument).
- **F-4**: derive `nbclean.__version__` from installed distribution metadata
  instead of a hardcoded `0.1.0`, and add a version consistency test.
- **F-5**: make `is_enabled()` robust to malformed or unexpected Jupyter config
  JSON structures (returns `False` instead of raising `AttributeError`).
- **F-6**: enforce nbformat 4.x structural validation (required keys, cell types,
  4.5 cell `id` pattern, attachments, output shapes, non-bool/non-negative
  `execution_count`) and cap bytes actually read from disk.
- **F-8**: re-check root containment before atomic replacement, plus
  multi-process concurrency and atomic-verification failure regression tests.

### Security / supply chain
- **F-3**: GitHub Actions pinned to commit SHAs, `permissions: {}` by default
  with per-job least privilege, `persist-credentials: false`, job timeouts,
  pinned `pip-audit`.
- **F-7**: activated `.github/workflows/publish.yml` for PyPI Trusted
  Publishing (OIDC, no API token), included `SECURITY.md` and `CHANGELOG.md`
  in the sdist, documented TOCTOU limits.
- **F-1**: documented `CODEOWNERS`, `branch-protection.json` and
  `docs/BRANCH_PROTECTION.md`; owner applied branch protection on `main`.
- 98 passing tests (up from 66).

## 0.1.1

Security hardening of file handling and CI (findings from the initial audit):
- Secure temporary files via `tempfile.mkstemp`, `fsync`, round-trip JSON
  verification before `os.replace`, inode-change retry, symlink handling and
  preserved permissions in `clean_file`.
- Atomic config installation that replaces symlinks instead of following them.
- Strict notebook validation, 100 MB size cap, CLI rejection of non-`.ipynb`
  paths, read-only CI permissions, `pip-audit` job, Dependabot and
  `SECURITY.md`.
- 20 security regression tests added (66 total).

## 0.1.0

First public release:
- Automatic notebook cleaning on save in Jupyter Notebook 7+ and JupyterLab 4
  through a Jupyter Server post-save hook, auto-enabled on install.
- Removes cell outputs, resets execution counts and strips volatile metadata
  while preserving sources, Markdown, attachments and existing post-save hooks.
- CLI (`nbclean`, `--check`, `--status`, `--install-config`), zero mandatory
  dependencies, Python 3.10+, MIT license.
