---
name: exec-plan
description: Coordinate cross-agent execution plans under `.exec-plans/<YYYYMMDD>-<slug>/`. Use when writing a self-contained plan for another agent to execute, dispatching an approved plan to external worker CLIs (single-track or parallel worktrees), executing an existing `.exec-plans/` plan and recording progress in `report.md`, or reviewing progress and completed work against `plan.md`, `report.md`, and `git diff`.
---

# Execution Plan Handoff

Coordinate planning, execution, and review across separate agent sessions through a repo-local, git-ignored directory at `.exec-plans/<YYYYMMDD>-<slug>/`.

## Shared contract

Each task lives under `.exec-plans/<task-id>/` (where `<task-id>` is `<YYYYMMDD>-<slug>`) and holds:

- `plan.md`: Self-contained execution contract authored by the planner. Treat hard constraints as read-only during execution, and suggested slices/touchpoints as the default implementation path.
- `report.md`: Living execution log maintained by the executor (`Progress`, `Surprises & Discoveries`, `Decision Log`, `Outcomes & Retrospective`). In parallel-track plans, individual tracks hand off via their worktree commit and final reply; `report.md` records the combined `Integration` pass.
- `review.md`: Optional revision list authored by the reviewer when follow-up fixes are required.

### Worktree and concurrency contract

When execution runs in isolated Git worktrees, bind every worktree bidirectionally to `<task-id>`:

- **Branch (primary identifier)**: `exec/<task-id>/<role>`, where `<role>` is `task` (single-track), `<track-id>` (parallel track), or `integrate` (parallel integration).
- **Worktree path**: `${XDG_STATE_HOME:-~/.local/state}/exec-plans/worktrees/<repo>/<task-id>/<role>` (use sibling `../<repo>.worktrees/<task-id>/<role>` only when cross-filesystem or relative sibling-repo layout requires it).

Non-`DONE` directories under `.exec-plans/` together with `git worktree list` serve as the repo-local concurrency board so parallel sessions can spot overlapping work, stale plans, and leftover worktrees.

Keep headings, status tokens (`READY`, `NOT_STARTED`, `IN_PROGRESS`, `DONE`, `BLOCKED`), paths, and commands in English. Write explanatory prose in the active conversation language.

For compacting a conversation into a temporary session summary instead of running a plan-execute-review loop, use the explicit `handoff` skill.

## Branch routing

Read only the branch matching the current request:

- **Plan** (draft or finalize an execution plan): read [plan.md](plan.md).
- **Dispatch** (orchestrate execution via an external worker CLI, including worktrees, parallel runs, review/revision, and integration): read [dispatch.md](dispatch.md).
- **Execute** (implement an existing `.exec-plans/` plan directly in the current session and update `report.md`): read [execute.md](execute.md).
- **Review** (check execution progress or verify completed work): read [review.md](review.md).
