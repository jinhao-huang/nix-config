# Public GitHub Issue Channel

## Templates and norms

- Inspect `.github/ISSUE_TEMPLATE/` (fallback `.github/ISSUE_TEMPLATE.md`, `docs/ISSUE_TEMPLATE`) via `gh api repos/<owner>/<repo>/contents/...`, falling back to `repos/<owner>/.github/contents/.github/ISSUE_TEMPLATE`.
- Read `.github/ISSUE_TEMPLATE/config.yml` (including `<owner>/.github` fallback): follow `contact_links` for redirected venues, and when `blank_issues_enabled: false`, use a matching template.
- Because `gh issue create` bypasses YAML issue forms and `blank_issues_enabled`, mirror each required field's `attributes.label` as a `###` heading with a concise answer beneath.
- Check 3–5 **triaged or maintainer-engaged** recent issues (labeled or `COMPLETED`) for title prefixes and formatting norms; skip untriaged submissions.

## Duplicate and freshness checks

- Search open and closed issues and PRs:
  ```bash
  gh issue list --repo <owner>/<repo> --state all --search "<keywords>" --json number,title,state,stateReason,url
  gh pr list --repo <owner>/<repo> --state all --search "<keywords>" --json number,title,state,url
  ```
- Inspect promising matches beyond titles; for closed issues, check `stateReason` (`COMPLETED` = possible regression, `NOT_PLANNED` = prior refusal/out-of-scope, `DUPLICATE` = canonical issue).
- Check recent commits touching affected files on `HEAD`—plus Discussions or an external tracker when `CONTRIBUTING.md` uses one.

## Title and metadata

- Target ~72 chars of plain symptom/outcome prose (e.g., `Port forwarding stalls after reconnect`); keep required component prefixes (`pkg/subpkg: ...`) and add bracketed tags only if templates require them.
- Check triage access (`gh api repos/<owner>/<repo> --jq '.permissions.triage'`) and labels (`gh label list --repo <owner>/<repo> --limit 100`) first; pass `--label`, `--type`, assignees, or milestones only when they exist, triage is `true`, and templates/bots do not set them.
- Use `--type` with care: `gh issue create --type` runs a second non-atomic mutation that can fail after creating the issue if permission is lacking.

## Submission

After explicit user approval of the exact draft (per [SKILL.md](SKILL.md)):

```bash
body=$(mktemp "${TMPDIR:-/tmp}/issue-body.XXXXXX")
# Write the approved Markdown body to "$body", then submit:
gh issue create --repo <owner>/<repo> --title "<title>" --body-file "$body"
rm -f "$body"
```

- Keep `XXXXXX` at the end of `mktemp` for macOS compatibility; use `--body-file`, never inline multiline `--body`.
- `--template` conflicts with `--body-file`, and `--web` fails at 8,192-byte URLs (and drops `--type`).
- For browser submission, attachments, or long drafts, link `https://github.com/<owner>/<repo>/issues/new?template=<file>` (or `.../issues/new/choose`).
- For YAML fields with `render:`, paste raw output without `<details>` or code fences.
