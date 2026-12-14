# Plan Branch

Produce a self-contained `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and matching `report.md` skeleton so a fresh session can implement and verify the task without chat history. Keep implementation source files untouched during planning.

## 1. Settle requirements and ground truth

- Resolve material ambiguities first; when key design decisions remain open, load [grilling](../grilling/SKILL.md).
- Inspect key target files, callers, conventions, and real validation commands. On large or multi-subsystem codebases, fan out read-only subagents in parallel to map areas before drafting; when competing interface shapes matter, optionally apply [design-it-twice](../codebase-design/DESIGN-IT-TWICE.md).
- **Check concurrent work**: inspect non-`DONE` `.exec-plans/*/report.md` and `git worktree list`. Flag stale or orphaned worktrees; note adjacent sibling plans under `Codebase Context & Touchpoints`, and warn the user to serialize, narrow, or merge if core contracts overlap.

## 2. Write the task directory

Create `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and `.exec-plans/<YYYYMMDD>-<slug>/report.md`. For large plans that split cleanly into 2+ independent concurrent modules, also read [parallel.md](parallel.md) before drafting.

### `plan.md` template

Separate **hard constraints** (`Purpose & Big Picture`, `Durable Decisions`, `Non-Goals`, `Verification`) from the **default path** (`Codebase Context & Touchpoints`, `Suggested Vertical Slices`):

```markdown
# Plan: <Short Action Title>

- Non-Goals: `<explicit areas, behaviors, or refactors to leave untouched>`

## Purpose & Big Picture

<User-visible goal, motivation, and expected observable behavior.>

## Durable Decisions

- <Hard invariants only: user-confirmed product/architecture choices and cross-track contracts. Leave internal implementation details to the executor.>

## Codebase Context & Touchpoints

- `<file or directory path>`: <role, existing idiom to follow, or gotcha uncovered during planning>

## Suggested Vertical Slices (Default Path)

Follow this default path unless the codebase reveals a cleaner or necessary adjustment; record material deviations.

1. **<Slice title>**: <End-to-end verifiable deliverable, expected files, and concrete behavior.>
   - Verify: `<command or check for this slice>`
2. **<Slice title>**: ...

## Verification (Definition of Done)

Run and pass all checks before marking `DONE`:

- `<exact test / typecheck / build / lint command>`

## Executor Rules

- Treat `plan.md` as read-only; the owning top-level session updates sibling `report.md` (dispatched workers return progress, deviations, and evidence in their reply).
```

Prefer **vertical slices** (end-to-end verifiable tracer bullets that stand as clean commits) over layer-by-layer checklists.

### `report.md` skeleton

```markdown
# Execution Report: <Short Action Title>

- Status: NOT_STARTED
- Plan: `plan.md`

## Progress

- [ ] 1. <Slice or Track / Integration item>

## Surprises & Discoveries

- None yet.

## Decision Log

- None yet.

## Outcomes & Retrospective

- Pending execution.
```

## 3. Handoff for confirmation

Reply with:

1. A brief summary of deliverables, durable decisions, and clickable paths to `plan.md` and `report.md`.
2. Recommended execution topology: **in-session single-track** (direct via [execute.md](execute.md), optionally on a local branch `exec/<task-id>/task` to keep build caches warm), **isolated worktree** (via [dispatch.md](dispatch.md)), or **parallel tracks** (noting any prerequisite base-branch stub and per-track complexity hints).
3. Invitation to review and confirm—including per-slice commit cadence for in-place runs. A simple approval launches the default in-harness path immediately; specify overrides in the same reply only if you want a non-default model, an external CLI, or elevated permissions.
