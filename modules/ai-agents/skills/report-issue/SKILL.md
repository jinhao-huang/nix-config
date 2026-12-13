---
name: report-issue
description: Draft or submit bug reports, feature requests, and security disclosures for GitHub issues, GitHub private vulnerability reporting, email, or other project trackers (upstream or local); not for pull requests, commits, or local bug diagnosis.
---

# Report Issue

Prepare concise, evidence-based reports that let a maintainer understand the problem, verify it, and decide next steps in under a minute. Default to external-maintainer standards: assume the reader does not share this chat context and will stop reading if the report is bloated.

## 1. Route target, channel, and policy

1. **Confirm the target project and venue**: establish the exact repository (`owner/repo`) or project contact rather than assuming the current checkout. Check whether the target is an external upstream project or the user's own repository.
2. **Triage security first and load the channel guide**:
   - **Security or private disclosure** (any unpatched vulnerability, auth or permission bypass, credential leak, remote code execution, or other non-public security weakness): route to a private channel immediately and read [private-disclosure.md](private-disclosure.md). Keep exploit details out of public issues and public searches.
   - **Public GitHub issue**: read [github-issue.md](github-issue.md).
   - **Other public venues** (GitLab, Bugzilla, mailing list, forum, email): match that venue's form fields or plain-text conventions, check for duplicates where searchable, and prepare a ready-to-paste draft unless a verified CLI path is requested.
3. **Apply project policy and duplicate status**: inspect `CONTRIBUTING.md`, `SECURITY.md`, `AI_POLICY.md`, and templates using the loaded guide. Project policy overrides this skill:
   - If the project forbids AI-written issue prose, switch to **evidence-pack mode** in Step 3 instead of drafting paste-ready prose.
   - If the project requires AI disclosure, follow its exact format; otherwise omit AI attribution footers.

This step is complete when the target, channel, applicable project policy, and duplicate status (for public venues) are established.

## 2. Verify facts and scope

- **One problem per report**: isolate a single bug, feature need, or vulnerability. List unrelated problems separately so the user can split them.
- **Re-triage on newly exposed security impact**: if verification uncovers a non-public security weakness, stop the public workflow immediately and switch to [private-disclosure.md](private-disclosure.md).
- **Separate observation from inference**: rely on commands, versions, and outputs actually observed. When a bug rests on code reading without a run, offer to reproduce it first or state plainly in the report that it was derived from code and not observed at runtime.
- **Minimal reproduction**: strip unrelated setup, files, and steps while keeping the failure reproducible. Include only the environment and version details that affect the behavior.
- **Preserve user framing and gaps**: keep the user's wording and certainty level. Ask concise clarifying questions only when missing facts would change the target, channel, or core claim; never invent versions, logs, or impact.

This step is complete when every claim to be reported is backed by verified evidence or explicitly marked unobserved.

## 3. Draft concisely for a human maintainer

- **Evidence-pack mode** (when project policy forbids AI-written prose): output only raw building blocks for the user to write in their own words—target venue, exact command or minimal repro, verbatim error snippet, version/environment line, and 2–4 terse factual bullets.
- **One-screen budget**: aim for under 200–300 words of prose (excluding code blocks, repro steps, and logs). Match length to substance—a small bug needs a tight paragraph and repro, not a multi-section spec.
- **Light structure**:
  - **Bug**: lead with what fails and its impact (1–2 sentences), then minimal repro, expected vs. observed behavior, exact error/log snippet, and relevant version/environment.
  - **Feature or task**: lead with the concrete limitation or user need (1–2 sentences), then desired observable behavior or completion criteria.
  - **Security**: follow the compact structure in [private-disclosure.md](private-disclosure.md).
- **Minimal formatting**: use plain paragraphs and flat bullets; use `#` headings only when a required template or genuinely multi-part report demands them. Drop inapplicable or empty sections instead of writing `N/A`. For logs longer than ~25 lines, fold them in `<details>` on Markdown/HTML trackers, or keep the decisive 5–10 lines inline (attaching via the channel on plain-text venues); for private disclosures, keep logs and PoCs inside the private channel rather than linking external hosts.
- **Problem, not prescription**: describe observable behavior and verified facts rather than speculating on root causes, naming files to edit, or laying out an implementation plan—unless the user explicitly asks to include a verified diagnosis or proposal.
- **Human voice**: write in the target project's language (defaulting to English unless the project or user specifies otherwise). Cut preamble, investigation narration ("I first tried..."), title restatement, rhetorical contrasts, closing recaps, emoji headers, and unverified severity claims. Leave prose paragraphs unwrapped for web trackers.

This step is complete when every remaining sentence adds a symptom, impact, reproduction step, observation, expected behavior, or required template field.

## 4. Scrub, confirm, and deliver

1. **Scrub sensitive data**: remove local paths (`/Users/...`, `/home/...`), private hostnames or IPs, internal repository names, tokens, secrets, and unrelated personal data.
2. **Present the scrubbed output**:
   - **Evidence-pack mode**: deliver the scrubbed raw evidence pack and exact target venue; do not submit it as an issue unless the user supplies their own human-written text to post.
   - **Draft or manual venues** (email, web forms, browser PVR link, or draft-only requests): present the exact target or recipient, channel, subject/title, metadata or labels (if any), and full body ready to review or send.
3. **Submit externally only on explicit approval**: run automated submission (`gh issue create --body-file` per [github-issue.md](github-issue.md), `gh api -X POST`, or automated email) only after the user reviews and explicitly approves the exact draft or payload.

This step is complete when the scrubbed evidence pack or draft is delivered to the user, or an explicitly approved submission finishes and its URL or confirmation is returned.
