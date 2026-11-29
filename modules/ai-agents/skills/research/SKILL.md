---
name: research
description: Investigate topics, technical comparisons, or background questions against primary sources and deliver cited findings. Use for substantive research; answer quick factual lookups and status questions directly.
---

Research thoroughly; report selectively. Identify the question the reader needs answered and the constraints that could change the answer. Reuse evidence already gathered in the session, and stop expanding once the requested questions have supported answers and remaining unknowns are explicit.

Delegate independent source investigation to fresh sub-agents when the client supports delegation and parallel reading avoids polluting the main context. Request findings backed by primary sources and explicit uncertainties.

## Evidence

- Investigate against **primary sources**: official docs, source code, specs, first-party APIs, or the original publication. Follow claims back to the source that owns them; secondary summaries supply leads, not proof.
- Attach supporting source links near factual claims. For changing information, record the research date and relevant version, commit, or publication date.
- Separate verified facts, inference, recommendations, and unresolved questions. Do not treat a video description or third-party transcript as a verified quotation or timestamp from the original recording.
- For repository comparisons, separate upstream changes from intentional local adaptations and account for supporting files as well as `SKILL.md`.

## Deliver

Lead with the answer and the condition or limitation that governs it. Before delivering, check whether a reader who has not seen your notes can answer their original questions from the output alone, with every claim tied to its evidence and missing data kept beside the conclusion it qualifies.

Choose the deliverable to fit the request and environment:

- **Default (chat):** Give a concise, self-contained, cited answer in chat.
- **Visual or interactive report:** When a comparison, mechanism, or deep investigation benefits from diagrams, charts, or interactive exploration — or when the user asks for an HTML report — load and follow the [visual-explainer skill](../visual-explainer/SKILL.md) (typically the `paper` or `editorial` register), keeping citations and limitations visible.
- **Markdown artifact:** Write a single cited Markdown file when requested, when persisting notes in a repository (following project conventions), for agent handoff, or when visual rendering is unavailable.
