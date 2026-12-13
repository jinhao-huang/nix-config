# Private and Security Disclosure Channel

## Confidentiality and safe deduplication

- Keep all exploit details, PoCs, and sensitive logs inside the private reporting channel—never post them to public issues, discussions, gists, pastes, or external hosts.
- Check whether a flaw is already public or fixed on default-branch `HEAD` using only generic component/symbol names or public CVE IDs—never paste exploit payloads or private PoCs into public searches. On GitHub, `gh api repos/<owner>/<repo>/security-advisories` is publicly readable and lists published GHSAs without sending search terms.

## Channel discovery and threat-model check

Check in order and always prefer the project's documented security channel over generic defaults:

1. **Repository security and AI policies**: locate `SECURITY.md` and the policy files listed in [SKILL.md](SKILL.md) in GitHub's precedence order (`.github/`, repo root, `docs/`, falling back to `<owner>/.github`), and follow external policy or threat-model URLs referenced in `SECURITY.md`. Extract the preferred address or portal, PGP key/fingerprint, supported versions, threat-model exclusions, one-issue-per-report or batch-coordination rules, email subject keywords, attachment bans, and reporter-credit instructions.
   - **Downgrade check**: if the project's threat model or exclusions clearly classify the issue as non-security (for example, an out-of-scope parser crash or recoverable panic crossing no trust boundary), confirm with the user and switch to [github-issue.md](github-issue.md) or the appropriate public venue.
2. **GitHub Private Vulnerability Reporting (PVR)** (on GitHub, when `SECURITY.md` directs to PVR or specifies no other channel): check whether PVR is enabled (publicly readable without admin rights):
   ```bash
   gh api repos/<owner>/<repo>/private-vulnerability-reporting
   ```
   When `{"enabled": true}`, use `https://github.com/<owner>/<repo>/security/advisories/new` and check `.github/VULNERABILITY_REPORT.yml` / `.yaml` (plus `<owner>/.github` fallback) for custom fields.
3. **External metadata and maintainer precedent**: if no repository policy or PVR exists, check `README.md`, `/.well-known/security.txt`, official security portals (such as HackerOne or Bugcrowd), and—using generic, non-sensitive terms such as `"SECURITY.md"` or `"report a vulnerability"`—public issue history for maintainer-designated private contacts (such as Slack/Matrix DM).
4. **No private channel found**: stop and ask the user how to proceed—for example, sending a brief, detail-free outreach message to a maintainer requesting a private channel before sharing vulnerability details.

## Security report fields

- **Subject / Summary**: affected component, version or commit, and vulnerability class in plain language (e.g., `Path traversal in archive extraction writes outside target directory`), honoring any subject prefix required by `SECURITY.md`.
- **Affected scope**: exact tested version/commit and required configuration or preconditions.
- **Minimal benign PoC**: smallest verified input or command demonstrating the flaw, plus observed vs. expected behavior (and a negative control when helpful to bound impact).
- **Concrete impact**: what an attacker meeting the stated preconditions can read, modify, bypass, or disrupt; include severity, CVSS, or CWE only when requested by the form and supported by evidence.
- **Suggested mitigation** (optional): 1–2 sentences of verified remediation direction only when helpful and allowed by project policy (omit unrequested patches).
- **Attribution** (when requested): confirm the user's preferred credit name/affiliation (or leave an explicit placeholder)—never pull names from local `git config` or OS environment automatically.

## Channel delivery

Deliver scrubbed drafts only; never send externally without explicit user approval (per [SKILL.md](SKILL.md)).

- **GitHub PVR**: map the draft to default advisory fields (or `VULNERABILITY_REPORT.yml`/`.yaml`) and provide `https://github.com/<owner>/<repo>/security/advisories/new` as the default for external repositories. Call `gh api -X POST repos/<owner>/<repo>/security-advisories/reports` only when the user explicitly requests CLI submission and approves the exact JSON payload (by schema only `summary` and `description` are required, though repositories may require `cwe_ids` or custom `VULNERABILITY_REPORT` sections; `severity` and `cvss_vector_string` are mutually exclusive; Fine-Grained PATs cannot grant `repository_advisories:write` on third-party public repositories).
- **Security email**: format as clean plain text with explicit `To:`, `Subject:`, and inline reproducer—omit attachments unless `SECURITY.md` requests them, avoid Markdown formatting (`#` headings, bold, tables) or raw HTML, and excerpt long logs inline. Highlight any published PGP key/fingerprint so the user can encrypt before sending. When sending multiple split reports to the same team, add a one-line cross-reference noting the companion email.
- **Direct message / chat channels** (Slack, Matrix, Discord, etc.): deliver two separate blocks—(1) a short, detail-free handshake message to send first confirming the maintainer's preferred handoff channel/format, and (2) the scrubbed full report held until confirmed, without `Subject:` headers, `#` headings, `**bold**`, or `<details>`, and with unwrapped paragraphs.
