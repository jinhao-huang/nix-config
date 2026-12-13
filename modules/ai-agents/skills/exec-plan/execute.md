# Execute Branch

Implement `.exec-plans/<YYYYMMDD>-<slug>/plan.md` accurately while exercising sound engineering judgment and delivering fresh verification evidence.

## 1. Establish baseline

- Read the target execution contract (`.exec-plans/<YYYYMMDD>-<slug>/plan.md` or the inline plan provided by the dispatcher), sibling `report.md` when present in the workspace (for coordinator-managed single-track, `Integration`, or direct runs), and sibling `review.md` or inline review findings if present (a revision pass addresses those findings while honoring the plan).
- Read applicable repository guidelines (`AGENTS.md`, `CLAUDE.md`) for the touched paths.
- Inspect `git status --short` before editing and preserve unrelated working-tree changes.
- When `report.md` is present in the workspace for a single-track or `Integration` pass, set it to `Status: IN_PROGRESS`.

## 2. Implement with judgment

- Treat `plan.md` as **read-only**. Honor its hard constraints: `Purpose & Big Picture`, `Durable Decisions`, `Non-Goals`, and `Verification (Definition of Done)`.
- Treat `Codebase Context & Touchpoints` and `Suggested Vertical Slices` as the **default implementation path**: follow them unless the actual codebase reveals a cleaner structure or an unforeseen dependency. Touch adjacent files when genuinely needed to deliver the goal cleanly (callers, exports, types, fixtures, config) while respecting `Non-Goals`.
- **Solve local surprises autonomously**: handle unlisted files, minor internal signature adjustments, or local idioms without pausing for permission. Record material deviations under `Decision Log` (`Decision` + `Rationale`) and unexpected codebase constraints or bugs under `Surprises & Discoveries` (`Observation` + concise `Evidence`).
- **Reserve `BLOCKED` for real stops**: stop and report `BLOCKED` (updating `Status: BLOCKED` in `report.md` when present in the workspace) only when a requirement is genuinely impossible or contradictory, requires breaking a `Durable Decision` (especially a cross-track contract) or `Non-Goal`, or carries an irreversible / high-blast-radius external impact. Document the blocker with concrete evidence and report back.
- **Verification integrity**: run `Verification (Definition of Done)` commands as specified, and never delete, skip, or weaken tests to hide a failure. When planned behavior changes intentionally obsolete existing test assertions, update those tests to match the new behavior and note the update in your report/summary.
- **Report hygiene (when `report.md` is present in the workspace)**: update `Progress` checkboxes in `report.md` at meaningful milestones, pauses, and completion.

### Parallel track & isolated worktree rules

Apply these rules when executing inside an isolated worktree (single-track, parallel track, or post-track `Integration`):

- **Worktree discipline (all roles)**:
  - If the dispatcher provisioned a fresh isolated worktree and assigned branch `exec/<task-id>/<role>` at `<base-commit>`, create and switch to that branch (`git checkout -b exec/<task-id>/<role> <base-commit>`) before editing. Otherwise respect the worktree's current Git branch—never switch to or alter the main checkout branch.
  - Commit each completed vertical slice or self-contained logical unit inside the current worktree as soon as its verification passes (following [git-commit](../git-commit/SKILL.md) conventions and describing the actual code/feature change rather than internal plan/orchestration labels) so every commit leaves the repository working and the coordinator can rebase and land the branch cleanly.
- **Parallel track**:
  - Center your changes in the track's `Primary Ownership` to avoid duplicating or colliding with another track's feature logic.
  - When a small edit to a shared file or another track's file is genuinely needed to compile or pass verification, make the minimal additive change rather than stopping with `BLOCKED`, and flag it explicitly in your final reply so `Integration` can reconcile any overlap cleanly.
  - Commit each completed vertical slice or self-contained logical unit once its scoped `Verify` commands pass. After all track deliverables and scoped `Verify` commands pass and are committed in the current worktree, deliver a concise structured handoff in your final reply: **branch name, head commit SHA, and commit list**, **changed files** (calling out any edits outside `Primary Ownership`), **material decisions or surprises**, and **exact verification commands and observed results**. (Do not rely on git-ignored files inside `.exec-plans/` to carry handoff state out of an isolated worktree.)
- **Integration stage**:
  - Run in a dedicated isolated integration worktree on branch `exec/<task-id>/integrate`.
  - Integrate each accepted track's full commit range (`<base-commit>..exec/<task-id>/<track-id>`, preferring clean linear history via `cherry-pick` or fast-forward when practical, or `merge` when appropriate), reconcile any overlapping or spillover edits in line with `Durable Decisions`, finish and commit remaining `Integration` slices and cross-track wiring, run the full `Verification (Definition of Done)`, and record final outcomes in `report.md` (or return them in your structured handoff if running in a harness-managed worktree without `report.md`).

## 3. Verify and report

- Run every applicable verification command: scoped track-local `Verify` commands for a parallel track, or every command in `Verification (Definition of Done)` for single-track and `Integration` passes.
- When `report.md` is present in the workspace for single-track or `Integration` passes, record under `Outcomes & Retrospective`:
  - Concise summary of changed files and delivered behavior against `Purpose & Big Picture`.
  - Exact verification commands run and their observed outcomes (pass/fail, counts, or key output).
  - Any remaining gaps, caveats, or follow-up items.
- Set `Status: DONE` in `report.md` (when present) only when every assigned deliverable is complete and every required check has fresh passing evidence. Otherwise set `IN_PROGRESS` or `BLOCKED` and state the exact gap.
- Create commits only when authorized by the user, `plan.md`, or an isolated worktree (single-track, parallel track, or `Integration`); once authorized, commit each self-contained logical unit or vertical slice as soon as its verification passes, preserving unrelated changes.

Completion requires `plan.md` unmodified, every assigned deliverable and verification command accounted for (in `report.md` when present, and in the structured handoff reply for isolated worktree workers), and a concise final summary stating status, branch name, head commit SHA, and commit list (in worktree mode), changed files (flagging edits outside `Primary Ownership` for parallel tracks), material decisions or surprises, and verification results.
