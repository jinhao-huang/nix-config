# Evidence-Pack Mode (When AI Prose Is Forbidden)

## Output only scrubbed raw building blocks

Deliver **raw evidence only**—template metadata, terse factual bullets, and verbatim repro output (omit prose paragraphs, finished titles, and draft body text):

- **Target and template**: venue/recipient, template URL, and required fields to fill (if AI assisted in discovery, remind the user to tick any native platform AI checkbox).
- **Verified facts**: **pinned ref**, verified `path/file:line` + symbol pointers, and 2–4 terse factual bullets (entry point, precondition, failing behavior, impact).
- **Minimal benign repro** (for bugs/security; note user-approved blocker if not run): smallest standalone reproducer and verbatim output.
- **Duplicate check**: relevant issues, PRs, or advisories found (or none).

## Delivery and submission

- Continue through [SKILL.md](SKILL.md) Step 4 (verify, scrub, and deliver without a finished title or draft body); submit externally *only* if policy allows agent submission **and** the user supplies human-written text and explicitly approves posting.

**Done when** all required fields and scrubbed raw facts/repro outputs are delivered through Step 4 with zero AI-written prose or finished titles.
