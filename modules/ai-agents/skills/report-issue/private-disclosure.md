# Private and Security Disclosure Channel

## Confidentiality and safe deduplication

- Keep exploit details, PoCs, and sensitive logs inside the private channel—never post them to public issues, discussions, gists, or pastes.
- Check public/fixed status on `HEAD` using only generic component/symbol names or public CVE IDs—never search with exploit payloads or private PoCs.
- On GitHub, fetch published advisories (publicly readable, zero search terms):
  ```bash
  gh api repos/<owner>/<repo>/security-advisories
  ```
  Use this call both to deduplicate against published GHSAs and to calibrate `Ecosystem`, `Package name`, version-prefix style, severity vs. CVSS, and CWE granularity.

## Channel discovery and template inspection

Check in order:

1. **Security policy**: from `SECURITY.md` (and linked threat models), extract preferred portal/address, PGP key/fingerprint, supported versions, threat-model exclusions, one-issue-per-report or batch rules, subject prefix, attachment rules, and credit instructions.
2. **GitHub Private Vulnerability Reporting (PVR)** (when `SECURITY.md` directs to PVR or specifies no other channel):
   - Check PVR status (no admin rights needed):
     ```bash
     gh api repos/<owner>/<repo>/private-vulnerability-reporting
     ```
   - When `{"enabled": true}`, **inspect the actual template first**:
     1. Check `repos/<owner>/<repo>/contents/.github/VULNERABILITY_REPORT.{yml,yaml}` via `gh api`.
     2. If absent, check `repos/<owner>/.github/contents/.github/VULNERABILITY_REPORT.{yml,yaml}` (org/account default).
     3. **Custom YAML form found**: map the report strictly to its `body` fields (`attributes.label`), honoring `required`, `min_length`, dropdowns, checkboxes, and `render:` (raw text, no fences or `<details>`).
     4. **No custom form found**: use GitHub's default PVR form—`Summary` (1–2 sentences: symptom, entry point, **pinned ref**, preconditions), `Details` (root cause + `file:line`/symbols), `Proof of concept` (`>= 150` chars: minimal repro + inline expected/observed output), `Impact` (attacker capabilities), plus structured metadata below.
     5. If an org/enterprise enforces an API-invisible form and the live web UI differs, re-align to the live UI.
3. **External contacts**: if no policy or PVR exists, check `README.md`, `/.well-known/security.txt`, security portals (HackerOne, Bugcrowd), and—using generic queries (`"SECURITY.md"`, `"report a vulnerability"`)—issue history for maintainer-designated private contacts.
4. **None found**: stop and ask the user how to proceed (e.g., a detail-free outreach message requesting a private channel).

## Security report fields

Apply [SKILL.md](SKILL.md) Step 3 across these fields (or custom template fields):

- **Title / Subject**: affected component and vulnerability class in plain terms (e.g., `Path traversal in archive extraction writes outside target directory`), honoring any `SECURITY.md` prefix.
- **Affected scope**: **pinned ref** and required config, privilege level, or preconditions.
- **Root cause & details**: 1–3 factual sentences tracing entry point to flawed sink with verified `path/file:line` + symbol anchors.
- **Minimal benign PoC**: smallest verified command/input/test with observed vs. expected output inline (plus negative control when helpful).
- **Concrete impact**: what an attacker meeting the preconditions can read, modify, bypass, or disrupt.
- **Attribution**:
  - *Authenticated portals* (GitHub PVR, HackerOne, Bugcrowd): omit from body unless `SECURITY.md`, a custom form, or the user explicitly requests affiliation/credit text.
  - *Accountless channels* (email, unauthenticated forms): include only when `SECURITY.md` requests it or the user wants credit.
  - Whenever attribution is included, confirm the exact name/affiliation with the user—never infer it from `git config` or env.

## Channel delivery

- **GitHub PVR (default Web UI)**: link `https://github.com/<owner>/<repo>/security/advisories/new`.
  - Structured metadata first (calibrated to published GHSAs):
    - `Title` and `Weaknesses` (CWE matching upstream granularity).
    - `Affected products`: `Ecosystem`, `Package name`, pure Advisory DB `Affected versions` range (e.g., `<= 1.2.3` or `>= 1.0.0, <= 1.2.3`; keep `v` only when the ecosystem or published GHSAs use it; no parenthetical notes or commit SHAs); leave `Patched versions` **blank** when unpatched (never `None`/`N/A`).
    - `Severity`: simple `Low`/`Moderate`/`High`/`Critical` by default; use CVSS only when required (never default to CVSS v4).
    - `I used AI assistance...`: handle per [SKILL.md](SKILL.md) Step 1.
  - Body boxes: present each field (`attributes.label` from custom YAML, or default `Summary` / `Details` / `Proof of concept` / `Impact`) ready to paste **without** an outer `###` heading inside the box—GitHub renders each label as a heading automatically (keep `### <Field>` only as dividers in an archived single file).
  - *CLI/API fallback (explicit user request only)*:
    - `gh api -X POST repos/<owner>/<repo>/security-advisories/reports` after user approval of the exact JSON payload (`summary` = Title; `description` = combined Markdown with `###` headings matching any enforced custom form; repos may also require `cwe_ids`).
    - API `severity` uses `low|medium|high|critical` (not `moderate`) and is mutually exclusive with `cvss_vector_string`; Fine-Grained PATs cannot grant `repository_advisories:write` on third-party public repos.
- **Security email**: **plain-text** with `To:`, `Subject:`, PGP key/fingerprint highlighted if published, attachments only if requested, and a one-line cross-reference for split companion emails.
- **DM / chat** (Slack, Matrix, Discord): two blocks—(1) brief detail-free handshake confirming preferred channel/format; (2) scrubbed report held until confirmed, unwrapped **plain-text** with no `Subject:`.
