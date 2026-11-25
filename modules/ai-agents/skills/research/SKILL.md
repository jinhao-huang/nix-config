---
name: research
description: Investigate topics, technical comparisons, or background questions against primary sources and deliver a cited report. Use for substantive research; answer quick factual lookups and status questions directly.
---

Research thoroughly; publish selectively. Identify the question the reader needs answered and the constraints that could change the answer. Reuse evidence already gathered in the session. Stop expanding the investigation when the requested questions have supported answers and remaining unknowns are explicit.

The current model can investigate and verify sources. Delegate independent source investigation when authorized and useful, requesting findings with evidence.

## Evidence

- Investigate against **primary sources**: official docs, source code, specs, first-party APIs, or the original speaker's publication. Follow claims back to the source that owns them; secondary summaries can supply leads.
- Link factual claims to their supporting sources near the claim. For changing information, record the research date and relevant version, commit, or publication date.
- Distinguish verified facts, inference, recommendations, and unresolved questions. A video description or third-party transcript does not establish an exact quotation or timestamp from the original recording.
- For repository comparisons, separate upstream changes from intentional local adaptations and account for supporting files as well as `SKILL.md`.

## Write the report with GPT-6.1 Terra

Use `gpt-6.1-terra` to author the report in the requested language and format and to make any substantive revisions. Use `medium` reasoning effort for writing. Choose `high` when weighing conflicting evidence or competing interpretations could change the conclusion. Use `low` for proofreading or minor wording edits.

If already running Terra at the selected effort, write directly. Otherwise delegate to that exact model and effort. In Codex, call `spawn_agent` with `model: "gpt-6.1-terra"`, `fork_turns: "none"`, and the selected `reasoning_effort`. Give the writer this skill's path, the user's question and constraints, who will read the report, and verified findings with their sources and uncertainties. Ask it to author the report itself, including the visuals, working interactions, and brief answer for chat. The coordinator can package and preview it, and return factual corrections to the writer.

If Terra cannot be selected or becomes unavailable before the report is ready, tell the user promptly what prevented it from writing and what research is already available. Wait for their choice before substituting another writer.

Write for someone who asked the question and has not read the investigation notes. Start with the answer and the reason it matters. For a choice, lead with the condition that changes the recommendation. For a question about how something works, follow one real example far enough to explain the result. Use the reader's vocabulary and introduce technical names when they help the reader understand or act.

## Show the answer in HTML

Build the explanation around what the reader can see and try. Whenever a visual can answer a question, lead with it and remove the paragraph it replaces. Draw mechanisms, relationships, and decision paths in labeled inline SVG. Align options and exact values in a semantic table. Plot measured trends and differences with units and direct labels. Put the finding in the caption and keep the source and any limitation that changes the interpretation beside it.

Make the report interactive wherever the reader can learn by doing. Let them step through a sequence, switch scenarios, filter a comparison, or vary an input and see the consequence in the same view. Show a meaningful starting state. For example, to explain two uploads named `map.pdf`, draw both paths to their stored files and let the reader select an upload to trace its ID. Use native HTML controls and inline JavaScript as needed. Label illustrative data and assumptions.

When the reader is choosing a frontend design, build every candidate as a working preview in the same report. Show the same representative content and task in each, side by side or with a switch at the same scale. Make the behavior that distinguishes the options operable. Put the tradeoff next to each preview, let the reader explicitly choose a named option, and give them a short, copyable selection to bring back to the conversation. A recommendation or an initially displayed preview does not count as the reader's choice.

## Package the report

Default to a single HTML report in the OS temporary directory with a fresh, descriptive filename. Persist a report in the repository only when the user explicitly requests it; then follow the project's format and location conventions. Honor an explicitly requested output format.

Copy [assets/report.html](assets/report.html) and fill its content. Replace `{{REPORT_LANG}}` with the language code, `{{REPORT_TITLE}}` with an HTML-escaped title, and `<!-- REPORT_CONTENT -->` with semantic HTML. Keep the existing CSS unless the content demonstrates a layout need. Use a project's established report template when one exists. The template provides layout primitives, not a list of sections to fill.

Use the report template for the surrounding document. For interface design work, apply the [frontend design skill](../frontend-design/SKILL.md) to the candidate interfaces.

Keep the main reading path short. Link to source files and diffs. Put source excerpts, implementation steps, and secondary cases in native `<details>` with a `<summary>` that names what the reader can inspect. Keep conclusions, prerequisites, and material risks visible. Include full source material when essential to the decision or requested for an offline archive. Add anchor navigation only when the report needs it.

Keep the report self-contained with inline CSS and SVG; core content must render without network access or script execution. Use `.table-wrap` for tables, with an accessible name and `tabindex="0"`. Follow the global language policy for rendered prose; keep markup, identifiers, and code comments in English.

Keep Markdown or structured research notes only when needed for agent handoff or ongoing maintenance; a second deliverable is not required by default.

## Verify and present

Before delivery, try answering the user's original questions using only the draft. Fill in any missing link between the evidence and the answer, and merge passages that explain the same thing twice. Keep unmeasured results or other missing evidence beside the conclusion they qualify.

Open the report with the available file-preview or browser tool. Check the opening, headings, tables, diagrams, and source links. Try each new interaction and check the visible result. For design choices, try the same task in each preview and verify the handoff names the option actually selected. Check new visuals and controls on a narrow screen and by keyboard. For template changes, also check printing and script-independent content. Reuse established template checks when unchanged. Fix observed problems and stop when these checks pass. State when visual verification was unavailable.

Give the user a brief direct answer, the decisive reason or limitation, and a clickable absolute path to the report. The conversation must be understandable on its own; leave the supporting detail in the report.
