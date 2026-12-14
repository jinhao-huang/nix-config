# Execute Branch

Implement `.exec-plans/<YYYYMMDD>-<slug>/plan.md` accurately with sound engineering judgment and fresh verification evidence.

## 1. Establish baseline

- Read `plan.md` (from `.exec-plans/<task-id>/plan.md` or inline from the dispatcher) and any inline review findings for a revision pass.
- **Single-writer `report.md` rule**: if running directly as the owning top-level session, set sibling `report.md` to `Status: IN_PROGRESS` and maintain it through completion. If running as a dispatched worker, never edit `report.md`—return progress, deviations, and evidence in your reply.
- **Isolated worktree setup**: when assigned `exec/<task-id>/<role>` off `<base-commit>`, run `git checkout -b exec/<task-id>/<role> <base-commit>` if not already on that branch (otherwise stay on the worktree's current task branch and never alter the main checkout branch). Copy any `.worktreeinclude` or untracked prerequisites listed by the dispatcher from the main checkout before building or testing (report `BLOCKED` if sandbox limits prevent reading them). For parallel tracks or `Integration`, also follow [parallel.md](parallel.md).

## 2. Implement and commit

- Treat `plan.md` as **read-only**. Honor `Purpose & Big Picture`, `Durable Decisions`, `Non-Goals`, and `Verification (Definition of Done)`.
- Follow `Codebase Context & Touchpoints` and `Suggested Vertical Slices` as the default path, adjusting cleanly when the codebase reveals a better structure or adjacent callers, types, or tests need updates. Record material deviations and unexpected constraints.
- Reserve `BLOCKED` for genuinely impossible or contradictory requirements, conflicts with a `Durable Decision` or `Non-Goal`, or irreversible external impact.
- Commit each verified vertical slice or self-contained logical unit as soon as its checks pass when commits are authorized (per [git-commit](../git-commit/SKILL.md), describing the actual code change without internal plan/track labels). Never delete, skip, or weaken tests to hide failures; update assertions only when planned behavior intentionally changes.

## 3. Verify and hand off

Run every applicable check (scoped track `Verify` for parallel tracks; full `Verification (Definition of Done)` for single-track and `Integration`). If running as the owning top-level session, record final outcomes and set `Status: DONE` (or `IN_PROGRESS`/`BLOCKED` with exact gaps) in `report.md`.

Return a concise structured summary:

1. **Status** (`DONE` / `BLOCKED` / `IN_PROGRESS`) and delivered behavior against `Purpose & Big Picture`.
2. **Git state** (when on a task/worktree branch): branch name, head commit SHA, commit list, and worktree path.
3. **Changed files** (flagging edits outside `Primary Ownership` on parallel tracks).
4. **Material decisions or surprises** (`Decision` + `Rationale`, or unexpected constraints).
5. **Exact verification commands and observed results** (plus any gaps or blockers).
