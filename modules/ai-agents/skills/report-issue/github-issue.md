# Public GitHub Issue Channel

## Conventions, policies, and templates

- Locate the policy files listed in [SKILL.md](SKILL.md) in GitHub's precedence order—`.github/`, repo root, `docs/`—falling back to `<owner>/.github` (treat 404 or empty listings as normal).
- **Upgrade stop-gate**: finish checking `SECURITY.md` and any linked threat model *before* running public issue or PR searches; if the issue falls inside the security boundary or is borderline, stop public discovery immediately and switch to [private-disclosure.md](private-disclosure.md).
- Inspect `.github/ISSUE_TEMPLATE/` (fallback `.github/ISSUE_TEMPLATE.md` or `docs/ISSUE_TEMPLATE`) via `gh api repos/<owner>/<repo>/contents/...` for external repositories, falling back to `repos/<owner>/.github/contents/.github/ISSUE_TEMPLATE` for org defaults.
- Read `.github/ISSUE_TEMPLATE/config.yml` (including `<owner>/.github` fallback) when present: follow `contact_links` for redirected categories (such as Discussions or an external tracker), and when `blank_issues_enabled: false`, follow a matching template.
- Because `gh issue create` bypasses YAML issue forms (`.yml`/`.yaml`) and `blank_issues_enabled`, mirror each required field's `attributes.label` as a `###` heading with a concise answer beneath, omitting optional empty fields. For `.md` templates, strip HTML comments and inapplicable sections (such as `Screenshots`).
- Inspect 3–5 **triaged or maintainer-engaged** recent issues (such as labeled component issues or `COMPLETED` closed issues) to match title prefix and formatting norms; skip raw untriaged submissions, which often model noisy user habits.

## Duplicate and freshness checks

- Search open and closed issues and pull requests with structured fields:
  ```bash
  gh issue list --repo <owner>/<repo> --state all --search "<keywords>" --json number,title,state,stateReason,url
  gh pr list --repo <owner>/<repo> --state all --search "<keywords>" --json number,title,state,url
  ```
- Inspect promising matches beyond titles. For closed issues, note `stateReason`: `COMPLETED` signals a possible regression, `NOT_PLANNED` a prior refusal or out-of-scope decision, and `DUPLICATE` the canonical issue.
- Also check recent commits touching the affected files on the default branch—plus Discussions or an external code-review tracker when `CONTRIBUTING.md` uses one—so fixes already landed or in flight are not re-reported.

## Title and metadata

- Target ~72 characters with plain symptom- or outcome-focused prose (e.g., `Port forwarding stalls after reconnect`). Preserve component or package-path prefixes required by repository convention (such as `pkg/subpkg: ...`) even if slightly longer; add bracketed or type tags only when templates require them.
- Check triage access (`gh api repos/<owner>/<repo> --jq '.permissions.triage'`) and available labels (`gh label list --repo <owner>/<repo> --limit 100`) first. Pass `--label`, `--type`, assignees, or milestones only when they exist in the repository, the caller has triage permission (`true`), and templates or bots do not assign them—`gh issue create --type` applies the type in a second, non-atomic mutation that can fail after creating the issue if permission is lacking.

## Submission

After explicit user approval of the exact draft (per [SKILL.md](SKILL.md)):

```bash
body=$(mktemp "${TMPDIR:-/tmp}/issue-body.XXXXXX")
# Write the approved Markdown body to "$body", then submit:
gh issue create --repo <owner>/<repo> --title "<title>" --body-file "$body"
rm -f "$body"
```

- Keep `XXXXXX` at the end of the `mktemp` template for macOS compatibility, and pass `--body-file` instead of inline multiline `--body`.
- Note that `--template` is mutually exclusive with `--body-file`, and `--web` errors once the generated URL reaches 8,192 bytes (and silently drops `--type`). For browser submission, file attachments, or long drafts, deliver the scrubbed draft with `https://github.com/<owner>/<repo>/issues/new?template=<file>` (or `.../issues/new/choose`); for YAML form fields with a `render:` attribute, paste raw output without `<details>` or code fences.
