---
name: exec-plan
description: Draft `.exec-plans/<YYYYMMDD>-<slug>/plan.md` for confirmation before editing code on large cross-module refactors, architectural migrations, or multi-phase features; also dispatch, execute, or review existing `.exec-plans/` plans.
---

# Execution Plan

Coordinate planning, execution, and review for large multi-phase tasks and isolated agent sessions under a repo-local, git-ignored directory at `.exec-plans/<task-id>/` (`<YYYYMMDD>-<slug>`).

## Shared contract

- `plan.md`: Self-contained execution contract authored during planning and **read-only** during execution. Separates hard constraints from the default implementation path.
- `report.md`: Living execution log (`Progress`, `Surprises & Discoveries`, `Decision Log`, `Outcomes & Retrospective`) and single source of lifecycle status (`NOT_STARTED`, `IN_PROGRESS`, `BLOCKED`, `DONE`). **Single-writer rule**: only the owning top-level session (direct executor or coordinator) edits `report.md`; dispatched workers never write `report.md` and hand off via Git commits and a structured reply.
- **Branch contract**: isolated execution worktrees commit onto `exec/<task-id>/<role>`, where `<role>` is `task` (single-track), `<track-id>` (parallel track), or `integrate` (parallel integration). Non-`DONE` directories under `.exec-plans/` plus `git worktree list` act as the concurrency board.
- Keep headings, status tokens, paths, and commands in English; write prose in the active conversation language.

## Branch routing

Read only the branch matching the current request:

- **Plan** (draft or revise a plan before editing code): read [plan.md](plan.md).
- **Execute** (implement an approved plan directly in-session or as a dispatched worker): read [execute.md](execute.md).
- **Dispatch** (orchestrate subagents, isolated worktrees, parallel tracks, review/revision, and safe landing): read [dispatch.md](dispatch.md).
- **Parallel tracks** (multi-track planning, track boundaries, and integration—load only when splitting into 2+ concurrent tracks): read [parallel.md](parallel.md).
- **Review** (check progress or verify completed work against Git state): read [review.md](review.md).
