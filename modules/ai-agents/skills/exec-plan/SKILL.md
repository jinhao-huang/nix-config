---
name: exec-plan
description: Coordinate cross-agent execution plans under `.exec-plans/<YYYYMMDD>-<slug>/`. Use when writing a self-contained plan, dispatching an approved plan (single-track or parallel worktrees via in-harness isolated workers or external worker CLIs), executing an existing `.exec-plans/` plan, or reviewing progress and completed work against `plan.md`, `report.md`, and `git diff`.
---

# Execution Plan Handoff

Coordinate planning, execution, and review across isolated agent sessions through a repo-local, git-ignored directory at `.exec-plans/<YYYYMMDD>-<slug>/`.

## Shared contract

Each task lives under `.exec-plans/<task-id>/` (where `<task-id>` is `<YYYYMMDD>-<slug>`) and holds:

- `plan.md`: Self-contained execution contract authored by the planner. Treat hard constraints as read-only during execution, and suggested slices/touchpoints as the default implementation path.
- `report.md`: Living execution log (`Progress`, `Surprises & Discoveries`, `Decision Log`, `Outcomes & Retrospective`). Parallel tracks and harness-managed isolated workers hand off via their worktree commit and structured reply; the coordinator or `Integration` pass records the combined outcome in `report.md`.
- `review.md`: Optional revision list authored by the reviewer when follow-up fixes are required.

### Worktree and concurrency contract

Bind every isolated execution worktree bidirectionally to `<task-id>`:

- **Branch (primary identifier)**: `exec/<task-id>/<role>`, where `<role>` is `task` (single-track), `<track-id>` (parallel track), or `integrate` (parallel integration). Both harness-managed and coordinator-managed worktrees commit onto this branch contract.
- **Coordinator-managed worktree path** (external CLI backend): `${XDG_STATE_HOME:-~/.local/state}/exec-plans/worktrees/<repo>/<task-id>/<role>` (use sibling `../<repo>.worktrees/<task-id>/<role>` only when cross-filesystem or relative sibling-repo layout requires it). For harness-native isolated worktrees, the harness manages the directory path while the worker checks out `exec/<task-id>/<role>`.

Non-`DONE` directories under `.exec-plans/` together with `git worktree list` serve as the repo-local concurrency board so parallel sessions can spot overlapping work, stale plans, and leftover worktrees.

Keep headings, status tokens (`READY`, `NOT_STARTED`, `IN_PROGRESS`, `DONE`, `BLOCKED`), paths, and commands in English. Write explanatory prose in the active conversation language.

For compacting a conversation into a temporary session summary instead of running a plan-execute-review loop, use the explicit `handoff` skill.

## Branch routing

Read only the branch matching the current request:

- **Plan** (draft or finalize an execution plan): read [plan.md](plan.md).
- **Dispatch** (orchestrate execution via the unified dispatcher—in-harness isolated workers or external worker CLIs, worktrees, parallel runs, review/revision, safe landing, and cleanup): read [dispatch.md](dispatch.md).
- **Execute** (implement an existing `.exec-plans/` plan as a dispatched worker or directly in the current session): read [execute.md](execute.md).
- **Review** (check execution progress or verify completed work): read [review.md](review.md).
