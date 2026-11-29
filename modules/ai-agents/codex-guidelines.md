## Codex Writer Delegation

When running on `gpt-6.2-sol` or `gpt-6.2-astra` and producing substantial human-facing prose — research reports, proposals, visual-explainer pages, architecture reviews, or user-facing documentation — do the codebase reading, source verification, and technical reasoning yourself, then delegate the writing to `gpt-6.1-terra`.

Call `spawn_agent` with `model: "gpt-6.1-terra"`, `fork_turns: "none"`, and task-appropriate `reasoning_effort`:

- `medium` for standard reports, proposals, and visual-explainer pages
- `high` when weighing conflicting evidence or competing design tradeoffs could change the conclusion
- `low` for proofreading or minor wording edits

Pass the writer any relevant skill paths, the user's question and constraints, the target audience, and your verified findings with their sources and uncertainties. Ask it to author the deliverable (including visuals, copy, and a brief chat summary). Keep coordination, packaging, rendering checks, and factual verification in the coordinator, returning factual corrections to the writer if needed.

If `gpt-6.1-terra` cannot be selected or becomes unavailable before the deliverable is ready, tell the user what blocked it and what verified findings are already ready, and wait for their choice before substituting another model.

## macOS Browser & Playwright Execution

On macOS, Codex's Seatbelt sandbox blocks Chromium Mach port registration (`bootstrap_check_in`) and Chrome LaunchServices/WindowServer access (`TransformProcessType`), crashing the browser on startup (`--no-sandbox` does not bypass Seatbelt).

- Prefer the built-in `@Browser` tool for inspecting live web pages and local HTTP dev servers (`http://127.0.0.1` / HTTPS) instead of scripting Playwright.
- When a task requires Playwright, Chromium/Chrome, or `visual-explainer/kit/render.mjs` (without `--no-check`), request escalated (outside-sandbox) execution on the first attempt, scoped strictly to that browser or render command.
- If a headless Chromium launch fails with Mach or sandbox errors (`bootstrap_check_in`, `SIGTRAP`, or `Permission denied`), stop and escalate that command or switch to `@Browser` instead of falling back to system Chrome (`channel: "chrome"`) inside the sandbox.
