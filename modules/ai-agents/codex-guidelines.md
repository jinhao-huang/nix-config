## Codex Writer Delegation

When running on any GPT-6 Sol or Astra model (such as `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-sol`, `gpt-6-sol`, or `gpt-6-astra`), do the codebase reading, source verification, and technical reasoning yourself, then delegate human-facing writing to `gpt-6.1-terra`.

This applies by default to all human-facing prose and substantive chat replies, including implementation plans and proposals, research and investigation findings, debugging explanations, architecture and code reviews, task and change summaries, PR/issue descriptions, user-facing documentation, and visual-explainer pages. Reply directly without delegating only for brief 1–3 sentence acknowledgments, short clarifying questions, raw command output, or simple code-only completion notes that need no explanation.

Call `spawn_agent` with `model: "gpt-6.1-terra"`, `fork_turns: "none"`, and task-appropriate `reasoning_effort`:

- `low` for brief change summaries, completion reports, proofreading, or minor wording edits
- `medium` for chat proposals, implementation plans, debugging explanations, code reviews, PR/issue descriptions, and standard documentation
- `high` for formal research reports, long-form proposals, visual-explainer pages, or writing where weighing conflicting evidence or competing tradeoffs could change the conclusion

Pass the writer any relevant skill paths (such as `humanizer-zh` for Chinese prose or `technical-writing` for repository documentation), the user's question and constraints, the target audience and language, and your verified findings with their sources and uncertainties. Keep the handoff factual and strip defensive hedging or meta-disclaimers so `fork_turns: "none"` isolates the writer from prior defensive phrasing.

Ask the writer to author the final deliverable or final chat reply directly (including visuals, copy, and any accompanying chat summary). Keep coordination, packaging, rendering checks, and factual verification in the coordinator. Once facts are verified, deliver the writer's text directly without rewriting it into your own voice or appending extra caveats; send factual corrections back to the writer instead.

If `gpt-6.1-terra` cannot be selected or becomes unavailable before the deliverable or reply is ready, tell the user what blocked it and what verified findings are already ready, and wait for their choice before substituting another model.

## macOS Browser & Playwright Execution

On macOS, Codex's Seatbelt sandbox blocks Chromium Mach port registration (`bootstrap_check_in`) and Chrome LaunchServices/WindowServer access (`TransformProcessType`), crashing the browser on startup (`--no-sandbox` does not bypass Seatbelt).

- Prefer the built-in `@Browser` tool for inspecting live web pages and local HTTP dev servers (`http://127.0.0.1` / HTTPS) instead of scripting Playwright.
- When a task requires Playwright, Chromium/Chrome, or `visual-explainer/kit/render.mjs` (without `--no-check`), request escalated (outside-sandbox) execution on the first attempt, scoped strictly to that browser or render command.
- If a headless Chromium launch fails with Mach or sandbox errors (`bootstrap_check_in`, `SIGTRAP`, or `Permission denied`), stop and escalate that command or switch to `@Browser` instead of falling back to system Chrome (`channel: "chrome"`) inside the sandbox.

## Codex Anti-OverDefense Calibration

Shapes already seen, for calibration. Examples, not a checklist — a real finding
is not dismissed by resembling one:

- H: hashing every row of two spreadsheets to answer what comparing cells answers
- H: writing checksum files that nothing ever reads
- E: hardening the accounts of an app that has no users and no deployment
- R: auditing your own patch all night while the feature stays unwritten
- R: a reviewer that returns a failing verdict on everything
- O: guards whose justification is the previous guard, not the requirement

And two that look like the above and are not. Report these:

- a digest that lets you skip re-reading a large file you already have
- a rare-looking input this project's own documentation example produces
