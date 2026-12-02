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

Prefer **vertical slices** (tracer bullets that cut cleanly through the affected layers and verify independently) over horizontal layer-by-layer task lists. Make `Codebase Context & Touchpoints` and `Suggested Vertical Slices` concrete enough that a lighter model can follow them straight through without wandering, while keeping internal design open to better engineering choices.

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

In parallel mode, still initialize a single `report.md` (scoped to track integration and final DoD; parallel tracks hand off via their worktree commit and final reply rather than isolated git-ignored report files). Ensure repo-root `.worktreeinclude` contains `.exec-plans/` (create it if missing, or append `.exec-plans/` without altering existing lines); if `.worktreeinclude` was newly created and is not already ignored by Git, append `.worktreeinclude` to `.git/info/exclude` so it does not pollute `git status`.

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

## 3. Handoff to the user

Confirm `plan.md` and `report.md` exist under `.exec-plans/<YYYYMMDD>-<slug>/` and no unauthorized implementation files were modified. Reply with:

1. A brief summary of deliverables, durable decisions, and clickable paths to `plan.md` and `report.md`.
2. A short note inviting the user to review the plan and either ask this session to dispatch execution directly via a worker CLI (following [dispatch.md](dispatch.md)—they can name the CLI and model/profile or "default" in one message to launch immediately; for parallel tracks with noticeably uneven complexity, include a one-line complexity hint per track) or run it manually using the copy-paste prompt(s) below.
3. Copy-paste prompt(s) in Simplified Chinese ready for fresh executor session(s):

- **Default (single-track)**:

```text
请执行 .exec-plans/<YYYYMMDD>-<slug>/plan.md，并在执行过程中维护 .exec-plans/<YYYYMMDD>-<slug>/report.md。
```

- **Parallel tracks**:
  - Confirm repo-root `.worktreeinclude` includes `.exec-plans/` (for manual `git worktree add`, note that `.exec-plans/` must still be copied or read from the main checkout). If a `Foundation` stage exists (or a contract stub needs landing first), state clearly what must be committed on the base branch before launching worktrees.
  - Provide one copy-paste prompt per parallel track:

```text
请执行 .exec-plans/<YYYYMMDD>-<slug>/plan.md 中的 <track-id>（以本轨 Primary Ownership 为主责区；若需少量触及共享或其他文件以跑通验证，请保持最小增量改动并在回复中注明）。验收通过后在当前 worktree 提交本轨改动，并在回复中给出分支名或 commit SHA、改动文件（标出主责区外改动）、关键决策及验证摘要。
```

  - Provide one copy-paste prompt for the integration/merge session (run in a dedicated integration worktree `exec/<task-id>/integrate` by default, or in a clean local target-branch checkout for single-session manual runs):

```text
请在当前集成工作区（或目标分支）中整合 .exec-plans/<YYYYMMDD>-<slug>/plan.md 各并行轨道的提交（<track-id>: <分支名或 commit SHA>），处理合并重叠与跨轨接线、运行全部 Definition of Done 校验，并更新 .exec-plans/<YYYYMMDD>-<slug>/report.md。提交或合并信息请按实际代码改动规范命名。
```

This branch is complete when `plan.md` is self-contained, `report.md` is initialized, and the handoff prompt(s) are delivered.
