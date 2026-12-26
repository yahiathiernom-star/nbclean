# Protecting `main` (owner setup)

This repository does not currently have branch protection on `main`
(verified via `GET /repos/yahiathiernom-star/nbclean/branches/main/protection`
→ `404 Branch not protected`). The settings below are **prepared but not
applied**: only the repository owner, authenticated with an admin token or
via the GitHub web UI, can enable them.

## 1. Apply branch protection

### Web UI (recommended)
`Settings → Branches → Branch protection rules → Add rule`:

- **Branch name pattern**: `main`
- **Require a pull request before merging**: ✅
  - **Required approvals**: `1`
  - **Require review from Code Owners**: ✅ (uses `.github/CODEOWNERS`,
    `* @yahiathiernom-star` — only the owner's review satisfies this)
  - **Dismiss stale pull request reviews when new commits are pushed**: ✅
  - **Require approval of the most recent reviewable push**: ✅
- **Require status checks to pass before merging**: ✅
  - **Require branches to be up to date before merging**: ✅
  - Select: `test (3.10)`, `test (3.11)`, `test (3.12)`, `security`
- **Require conversation resolution before merging**: ✅
- **Do not allow bypassing the above settings**: ✅ (enforces rules for admins too)
- **Allow force pushes**: ❌ disabled
- **Allow deletions**: ❌ disabled
- **Restrict who can push to matching branches**: leave disabled (PR-only, no direct pushes)

### Equivalent API call (owner admin token)
```bash
gh api -X PUT repos/yahiathiernom-star/nbclean/branches/main/protection \
  --input .github/branch-protection.json
```

### Why Code Owners for "owner-only approval"
GitHub's standard branch protection API has **no field restricting approvers
to specific users**; the "Limit approvers to specified people/teams" option is
only available with certain GitHub plans/organization rulesets. On a public
repository, `CODEOWNERS` + **Require review from Code Owners** + `1 approval`
is the supported way to ensure other contributors cannot approve in place of
the owner. Note that GitHub still does not allow an author to approve their
own PR unless "Allow self-review" is enabled (keep it disabled).

## 2. Restrict GitHub Actions (F-3)

Via the owner's admin token:
```bash
gh api -X PUT repos/yahiathiernom-star/nbclean/actions/permissions \
  -f enabled=true -f allowed_actions=selected
```
Then allow only the SHA-pinned actions used by the workflows:
`actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1`,
`actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`,
`pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086`.
If `sha_pinning_required` is not available on the current GitHub plan, the
SHA pinning in the workflow files still applies; verify with
`GET /repos/.../actions/permissions` rather than assuming.

## 3. Enable Dependabot security alerts (F-7)

`Settings → Code security and analysis → Dependabot alerts` → Enable
(currently disabled: `GET /vulnerability-alerts` → 404).

## 4. Verify after applying

```bash
gh api repos/yahiathiernom-star/nbclean/branches/main/protection
gh api repos/yahiathiernom-star/nbclean/actions/permissions
gh api repos/yahiathiernom-star/nbclean/vulnerability-alerts
```
