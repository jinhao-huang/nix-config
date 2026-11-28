# Execute Branch

Implement `.exec-plans/<YYYYMMDD>-<slug>/plan.md` accurately while keeping sibling `report.md` up to date with verifiable evidence.

## 1. Establish baseline

- Read the target `plan.md`, sibling `report.md`, and sibling `review.md` if present (a revision pass addresses `review.md` while honoring `plan.md`).
- Read applicable repository guidelines (`AGENTS.md`, `CLAUDE.md`) for the touched paths.
- Inspect `git status --short` before editing and preserve unrelated working-tree changes.
- Update `report.md` to `Status: IN_PROGRESS`.

## 2. Implement slice by slice

- Treat `plan.md` as a **read-only contract**.
- Execute the vertical slices in order, staying strictly within `Scope`, `Non-Goals`, and `Durable Decisions`.
- After each slice (and at every pause point), update `Progress` checkboxes in `report.md`.
- Record unexpected codebase behavior, constraints, or bugs under `Surprises & Discoveries` as `Observation` + concise `Evidence` (command output, error snippet, or file/line).
- Record any implementation tradeoff or minor adjustment under `Decision Log` as `Decision` + `Rationale` + `Date`.
- When a requirement in `plan.md` is impossible, contradictory, or requires a material scope or interface change, stop rather than improvising: set `Status: BLOCKED` in `report.md`, document the blocker with evidence, and report back.
- Keep verification intact: preserve existing tests and Definition of Done commands as written rather than deleting, skipping, or weakening them to force a pass.

## 3. Verify and report

- Run every command listed in `plan.md`'s `Verification (Definition of Done)` section.
- Record under `Outcomes & Retrospective` in `report.md`:
  - Concise summary of changed files and delivered behavior against `Purpose & Big Picture`.
  - Exact verification commands run and their observed outcomes (pass/fail, counts, or key output).
  - Any remaining gaps, caveats, or follow-up items.
- Set `Status: DONE` in `report.md` only when every slice is complete and every Definition of Done check has fresh passing evidence. Otherwise set `IN_PROGRESS` or `BLOCKED` and state the exact gap.
- Create commits only if the user or `plan.md` explicitly requested them.

Completion requires `plan.md` unmodified, every slice and verification command accounted for in `report.md`, and a concise final summary stating status, changed files, and verification results.
