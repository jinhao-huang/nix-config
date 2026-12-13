# Plan Branch

Produce a self-contained execution contract in `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and a matching `report.md` skeleton so an executor in a fresh session can implement and verify the task without chat history.

## 1. Settle requirements and ground truth

- Resolve material ambiguities before writing. When key decisions remain open, load and follow the [grilling skill](../grilling/SKILL.md).
- Investigate discoverable facts directly: read repository instructions (`AGENTS.md`, `CLAUDE.md`), key target files, callers, conventions/idioms, and real validation commands.
- **Check concurrent plans and active worktrees** before finalizing the plan:
  - Inspect all non-`DONE` directories under `.exec-plans/*/` (`plan.md` and `report.md`) and run `git worktree list`, cross-referencing the `exec/<task-id>/<role>` naming contract from [SKILL.md](SKILL.md):
    - **Active**: a `READY` / `IN_PROGRESS` / `BLOCKED` plan with matching `exec/<task-id>/*` worktree(s) (or a freshly prepared `READY` plan), plus any external non-`exec/*` worktree.
    - **Stale / orphan**: an `IN_PROGRESS` plan with no matching `exec/<task-id>/*` worktree (likely abandoned—mention to the user without blocking blindly), or an `exec/<task-id>/*` worktree whose plan is `DONE` or removed (leftover orphan—flag for cleanup).
  - Handle overlaps by severity:
    - **Disjoint**: proceed normally.
    - **Adjacent / shared glue**: add a brief `Concurrent Plans` note under `Codebase Context & Touchpoints` naming the sibling task and its active area so the executor avoids opportunistic refactors there.
    - **Heavy core or contract overlap**: warn the user during planning and propose options (serialize after the active plan lands, narrow/split boundaries, or merge into one plan).
- Keep implementation source files untouched during planning, unless the user explicitly approves committing a minimal shared contract stub on the base branch to accelerate parallel worktrees (see Parallel tracks).

## 2. Write the task directory

Once the design is settled (or when the user asks to write the plan), create `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and initialize `.exec-plans/<YYYYMMDD>-<slug>/report.md`.

### `plan.md` structure

Separate **hard constraints** (`Purpose & Big Picture`, `Durable Decisions`, `Non-Goals`, `Verification`) from the **default implementation path** (`Codebase Context & Touchpoints`, `Suggested Vertical Slices`). Write for an executor with zero memory of this conversation:

```markdown
# Plan: <Short Action Title>

- Status: READY
- Non-Goals: `<explicit areas, behaviors, or refactors to leave untouched>`

## Purpose & Big Picture

<User-visible goal, motivation, and expected observable behavior.>

## Durable Decisions

- <Hard invariants only: user-confirmed product/architecture choices and cross-track interface contracts. Leave internal implementation details to the executor.>

## Codebase Context & Touchpoints

- `<file or directory path>`: <role, existing pattern/idiom to follow, or gotcha uncovered during planning>

## Suggested Vertical Slices (Default Path)

Follow this default path unless the codebase reveals a cleaner or necessary adjustment; record material deviations in `Decision Log`.

1. **<Slice title>**: <End-to-end verifiable deliverable, expected files, and concrete behavior.>
   - Verify: `<command or check for this slice>`
2. **<Slice title>**: ...

## Verification (Definition of Done)

Run and pass all checks before marking `DONE`:

- `<exact test / typecheck / build / lint command>`

## Executor Rules

- Treat `plan.md` as read-only; record progress, material deviations, and evidence in sibling `report.md`.
```

Prefer **vertical slices** (tracer bullets that cut cleanly through the affected layers, verify independently, and stand as self-contained commits when commits are authorized) over horizontal layer-by-layer task lists. Make `Codebase Context & Touchpoints` and `Suggested Vertical Slices` concrete enough that a lighter model can follow them straight through without wandering, while keeping internal design open to better engineering choices.

### Parallel tracks (optional, for large plans)

Keep the default single-track layout (`plan.md` + `report.md`) for small and medium tasks. Switch to parallel tracks when a large plan splits cleanly into independent features or modules that can run concurrently in isolated worktrees:

1. **Default to zero `Foundation` (contract-first)**: Lock shared interfaces, data shapes, and path conventions in `Durable Decisions` so parallel tracks can launch immediately against the agreed contract—using minimal local stubs where needed and leaving shared glue/wiring to `Integration`.
   - Introduce a sequential `Foundation` stage **only** when heavy shared infrastructure (such as a database migration, build/dependency overhaul, or core runtime refactor) prevents tracks from building or testing their own logic.
   - If parallel worktrees only need a tiny pure contract stub (types/interfaces with zero business logic) to compile, offer to land and commit that stub on the base branch right after plan approval rather than spinning up a separate `Foundation` session.
2. **Parallel Tracks (`track-a`, `track-b`, ...)**: For each track, specify:
   - `Primary Ownership`: the main module, directory, or feature responsibility this track owns (coordinate responsibility to avoid duplicate work or competing refactors—not a rigid file whitelist).
   - `Codebase Context & Touchpoints` and `Suggested Vertical Slices (Default Path)` for that track.
   - Scoped track-local `Verify` commands that pass independently of unmerged sibling tracks (defer full cross-module checks to `Integration`).
3. **Integration** (sequential, after all tracks commit): merge track commits, reconcile any overlapping or spillover edits in line with `Durable Decisions`, finish cross-track wiring, and run the full `Verification (Definition of Done)`.

In parallel mode, still initialize a single `report.md` (scoped to track integration and final DoD; parallel tracks hand off via their worktree commit and structured reply rather than isolated git-ignored report files).

### `report.md` skeleton

Initialize sibling `report.md` so the executor (or `Integration` pass) writes into a consistent structure:

```markdown
# Execution Report: <Short Action Title>

- Status: NOT_STARTED
- Plan: `plan.md`

## Progress

- [ ] 1. <Slice 1 title (or Track / Integration item)>
- [ ] 2. <Slice 2 title>

## Surprises & Discoveries

- None yet.

## Decision Log

- None yet.

## Outcomes & Retrospective

- Pending execution.
```

## 3. Handoff to dispatch

Confirm `plan.md` and `report.md` exist under `.exec-plans/<YYYYMMDD>-<slug>/` and no unauthorized implementation files were modified. Reply with:

1. A brief summary of deliverables, durable decisions, and clickable paths to `plan.md` and `report.md`.
2. Any prerequisite `Foundation` stage or base-branch contract stub that must land before parallel worktrees branch off, plus a one-line complexity hint per track when parallel tracks have noticeably uneven complexity.
3. A short invitation to review the plan and confirm dispatch (following [dispatch.md](dispatch.md)): note that the user can reply in one message naming the target backend (current harness or external worker CLI) and model/profile (or "default") to launch immediately. When heavy non-relocatable build caches or explicit preference favor in-place execution over a worktree, also confirm per-slice commit cadence (optionally on a dedicated local task branch) in that same prompt.

This branch is complete when `plan.md` is self-contained, `report.md` is initialized, and the plan summary and dispatch handoff are delivered.
