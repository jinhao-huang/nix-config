# Execute Branch

Implement `.exec-plans/<YYYYMMDD>-<slug>/plan.md` accurately while keeping its execution report (`report.md`, or `reports/<track-id>.md` / `reports/integration.md` in parallel mode) up to date with verifiable evidence.

## 1. Establish baseline

- Read the target `plan.md`, the active report file (`report.md`, `reports/<track-id>.md`, or `reports/integration.md`), and sibling `review.md` if present (a revision pass addresses `review.md` while honoring `plan.md`).
- Read applicable repository guidelines (`AGENTS.md`, `CLAUDE.md`) for the touched paths.
- Inspect `git status --short` before editing and preserve unrelated working-tree changes.
- Update the active report file to `Status: IN_PROGRESS`.

## 2. Implement slice by slice

- Treat `plan.md` as a **read-only contract**.
- Execute the assigned vertical slices in order, staying strictly within `Scope` (or the assigned track's `Owned Scope` in parallel mode), `Non-Goals`, and `Durable Decisions`.
- After each slice (and at every pause point), update `Progress` checkboxes in the active report file.
- Record unexpected codebase behavior, constraints, or bugs under `Surprises & Discoveries` as `Observation` + concise `Evidence` (command output, error snippet, or file/line).
- Record any implementation tradeoff or minor adjustment under `Decision Log` as `Decision` + `Rationale` + `Date`.
- When a requirement in `plan.md` is impossible, contradictory, or requires a material scope or interface change, stop rather than improvising: set `Status: BLOCKED` in the active report file, document the blocker with evidence, and report back.
- Keep verification intact: preserve existing tests and Definition of Done commands as written rather than deleting, skipping, or weakening them to force a pass.

### Parallel track & isolated worktree rules

Apply these rules only when executing a parallel track or the post-track `Integration` stage:

- **Parallel track**: stay strictly inside the track's `Owned Scope` and write only to `reports/<track-id>.md`. Respect the worktree's current Git state (including detached `HEAD`)—do not switch to or alter the main checkout branch. Once track-local checks pass, commit the track's changes in the current worktree (so a later merge session can integrate them cleanly regardless of detached `HEAD`) and include the **branch name or commit SHA**, changed files, and concise verification summary in your final reply, since git-ignored report files in an isolated worktree may not be synced back automatically.
- **Integration stage**: run in the target branch checkout (or a single dedicated integration worktree if the local checkout has unrelated work). Integrate the reported track commits (preferring clean linear history via `cherry-pick` or fast-forward when practical, or `merge` when appropriate), resolve any conflicts in line with `plan.md`'s `Durable Decisions`, finish any remaining `Integration` slices, run the full `Verification (Definition of Done)`, and record outcomes in `reports/integration.md`.
- **Commit naming**: describe the actual code or feature change using the repository's commit conventions—never use internal plan/orchestration labels (such as `Merge wave 1`, `track-a`, `slice 2`, or `exec-plan`) in commit or merge messages.

## 3. Verify and report

- Run every applicable verification command: track-local `Verify` commands for a parallel track, or every command in `Verification (Definition of Done)` for single-track and `Integration` passes.
- Record under `Outcomes & Retrospective` in the active report file:
  - Concise summary of changed files and delivered behavior against `Purpose & Big Picture`.
  - Exact verification commands run and their observed outcomes (pass/fail, counts, or key output).
  - Any remaining gaps, caveats, or follow-up items.
- Set `Status: DONE` in the active report file only when every assigned slice is complete and every required check has fresh passing evidence. Otherwise set `IN_PROGRESS` or `BLOCKED` and state the exact gap.
- Create commits only if the user or `plan.md` explicitly requested them, or when completing a parallel track inside an isolated worktree for handoff to a merge session.

Completion requires `plan.md` unmodified, every assigned slice and verification command accounted for in the active report file, and a concise final summary stating status, changed files, verification results (plus branch name or commit SHA for parallel tracks).
