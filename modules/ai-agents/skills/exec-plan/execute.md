# Execute Branch

Implement `.exec-plans/<YYYYMMDD>-<slug>/plan.md` accurately while exercising sound engineering judgment and delivering fresh verification evidence.

## 1. Establish baseline

- Read the target `plan.md`, sibling `report.md` (for single-track or `Integration` passes), and sibling `review.md` if present (a revision pass addresses `review.md` while honoring `plan.md`).
- Read applicable repository guidelines (`AGENTS.md`, `CLAUDE.md`) for the touched paths.
- Inspect `git status --short` before editing and preserve unrelated working-tree changes.
- For single-track or `Integration` passes, set `report.md` to `Status: IN_PROGRESS`.

## 2. Implement with judgment

- Treat `plan.md` as **read-only**. Honor its hard constraints: `Purpose & Big Picture`, `Durable Decisions`, `Non-Goals`, and `Verification (Definition of Done)`.
- Treat `Codebase Context & Touchpoints` and `Suggested Vertical Slices` as the **default implementation path**: follow them unless the actual codebase reveals a cleaner structure or an unforeseen dependency. Touch adjacent files when genuinely needed to deliver the goal cleanly (callers, exports, types, fixtures, config) while respecting `Non-Goals`.
- **Solve local surprises autonomously**: handle unlisted files, minor internal signature adjustments, or local idioms without pausing for permission. Record material deviations under `Decision Log` (`Decision` + `Rationale`) and unexpected codebase constraints or bugs under `Surprises & Discoveries` (`Observation` + concise `Evidence`).
- **Reserve `BLOCKED` for real stops**: stop and report `BLOCKED` (updating `Status: BLOCKED` in `report.md` for single-track/`Integration` passes) only when a requirement is genuinely impossible or contradictory, requires breaking a `Durable Decision` (especially a cross-track contract) or `Non-Goal`, or carries an irreversible / high-blast-radius external impact. Document the blocker with concrete evidence and report back.
- **Verification integrity**: run `Verification (Definition of Done)` commands as specified, and never delete, skip, or weaken tests to hide a failure. When planned behavior changes intentionally obsolete existing test assertions, update those tests to match the new behavior and note the update in your report/summary.
- **Report hygiene (single-track / Integration)**: update `Progress` checkboxes in `report.md` at meaningful milestones, pauses, and completion.

### Parallel track & isolated worktree rules

Apply these rules when executing inside an isolated worktree (single-track, parallel track, or post-track `Integration`):

- **Worktree discipline (all roles)**:
  - Respect the worktree's current Git branch or detached `HEAD`—never switch to or alter the main checkout branch.
  - Commit verified changes inside the current worktree using the repository's commit conventions (describing the actual code/feature change rather than internal plan/orchestration labels) so the coordinator can rebase and land the branch cleanly.
- **Parallel track**:
  - Center your changes in the track's `Primary Ownership` to avoid duplicating or colliding with another track's feature logic.
  - When a small edit to a shared file or another track's file is genuinely needed to compile or pass verification, make the minimal additive change rather than stopping with `BLOCKED`, and flag it explicitly in your final reply so `Integration` can reconcile any overlap cleanly.
  - Run the track's scoped `Verify` commands. Once passing, commit the track's changes in the current worktree and deliver a concise structured handoff in your final reply: **branch name or commit SHA**, **changed files** (calling out any edits outside `Primary Ownership`), **material decisions or surprises**, and **verification results**. (Do not rely on git-ignored files inside `.exec-plans/` to carry handoff state out of an isolated worktree.)
- **Integration stage**:
  - Run in a dedicated integration worktree (`exec/<task-id>/integrate`) by default (or in a clean target-branch checkout only during manual single-session execution).
  - Integrate the reported track commits (preferring clean linear history via `cherry-pick` or fast-forward when practical, or `merge` when appropriate), reconcile any overlapping or spillover edits in line with `Durable Decisions`, finish remaining `Integration` slices and cross-track wiring, commit the integrated result, run the full `Verification (Definition of Done)`, and record final outcomes in `report.md`.

## 3. Verify and report

- Run every applicable verification command: scoped track-local `Verify` commands for a parallel track, or every command in `Verification (Definition of Done)` for single-track and `Integration` passes.
- For single-track and `Integration` passes, record under `Outcomes & Retrospective` in `report.md`:
  - Concise summary of changed files and delivered behavior against `Purpose & Big Picture`.
  - Exact verification commands run and their observed outcomes (pass/fail, counts, or key output).
  - Any remaining gaps, caveats, or follow-up items.
- Set `Status: DONE` in `report.md` only when every assigned deliverable is complete and every required check has fresh passing evidence. Otherwise set `IN_PROGRESS` or `BLOCKED` and state the exact gap.
- Create commits only if the user or `plan.md` explicitly requested them, or when running inside an isolated worktree (single-track, parallel track, or `Integration`) for handoff and landing.

Completion requires `plan.md` unmodified, every assigned deliverable and verification command accounted for (in `report.md` for single-track/`Integration`, or in the handoff reply for a parallel track), and a concise final summary stating status, changed files, verification results, and—for parallel tracks—branch name or commit SHA plus any edits outside `Primary Ownership`.
