# Private and Security Disclosure Channel

Use this guide for unpatched security vulnerabilities or any report routed through a private channel (GitHub Private Vulnerability Reporting, security email/PGP, or a vendor security portal).

## 1. Confidentiality boundary

- Never create a public issue, public discussion, public gist, paste, or external file-host link containing exploit details or unpatched vulnerability mechanics.
- Do not search public issues with sensitive exploit details or private PoC payloads. Confirm whether the issue is already public before using public channels.

## 2. Discover the reporting channel

Check in order and prefer the project's documented security channel:

1. **`SECURITY.md`**: check repo root, `.github/SECURITY.md`, `docs/SECURITY.md`, and org-level `<owner>/.github` (via `gh api repos/<owner>/<repo>/contents/...` for external repos). Note the preferred reporting address, portal, PGP key/fingerprint, supported versions, out-of-scope exclusions, embargo terms, required fields, and any AI-use or disclosure rules.
2. **GitHub Private Vulnerability Reporting (PVR)**: check whether PVR is enabled on a GitHub repository:
   ```bash
   gh api repos/<owner>/<repo>/private-vulnerability-reporting
   ```
   When `{"enabled": true}`, the web form is `https://github.com/<owner>/<repo>/security/advisories/new`. Also check for a custom `.github/VULNERABILITY_REPORT.yml` (and `<owner>/.github` fallback) so required form fields are covered.
3. **External security metadata**: if no repository policy exists, check the project website's `/.well-known/security.txt`, documentation, or official security portal (such as HackerOne or Bugcrowd).
4. **No private channel found**: stop and ask the user how to proceed—for example, contacting a maintainer privately to request a security channel before sharing vulnerability details.

## 3. Concise security report structure

Keep the report brief, verifiable, and free of speculation or severity inflation:

- **Subject / Summary**: affected component, version or commit, and vulnerability class in plain language (for example, `Path traversal in archive extraction writes outside target directory`).
- **Affected scope**: exact version(s), commit or package, and required configuration or preconditions.
- **Minimal reproduction / PoC**: smallest verified input, command, or request demonstrating the flaw, plus observed vs. expected behavior. Mark code-read-only findings plainly as not executed at runtime.
- **Concrete impact**: what an attacker meeting the stated preconditions can read, modify, bypass, or disrupt. Avoid speculative blast-radius claims; include severity, CVSS, or CWE only when the target form asks for them and the evidence supports them.
- **Suggested mitigation** (optional): 1–2 sentences only when verified and directly helpful; omit speculative patches.

## 4. Channel delivery

Deliver the scrubbed draft and exact destination; run programmatic submission only after explicit user approval:

- **GitHub Private Vulnerability Reporting**: map the draft to the default advisory fields (or `VULNERABILITY_REPORT.yml`) and provide `https://github.com/<owner>/<repo>/security/advisories/new` for browser submission. Only submit via `gh api -X POST repos/<owner>/<repo>/security-advisories/reports` when the user explicitly requests CLI submission and approves the exact JSON payload (default `gh` tokens may lack `repository_advisories:write`).
- **Security email**: format as clean plain text with explicit `To:`, `Subject:`, and short body (avoid complex Markdown tables or HTML tags that degrade in plain-text mail clients). When `SECURITY.md` publishes a PGP key or fingerprint, highlight it so the user can encrypt before sending. Never send email autonomously without explicit user action or approval.
- **Web portal or third-party platform**: organize the draft to match the portal's required fields for direct copy-paste.
