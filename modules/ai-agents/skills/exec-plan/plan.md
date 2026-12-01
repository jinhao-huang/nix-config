# Plan Branch

Produce a self-contained execution contract in `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and a matching `report.md` skeleton so an executor in a fresh session can implement and verify the task without chat history.

## 1. Settle requirements and ground truth

- Resolve material ambiguities before writing. When key decisions remain open, load and follow the [grilling skill](../grilling/SKILL.md).
- Investigate discoverable facts directly: read repository instructions (`AGENTS.md`, `CLAUDE.md`), exact target files, callers, conventions, and real validation commands.
- Keep implementation source files untouched during planning.

## 2. Write the task directory

Once the design is settled (or when the user asks to write the plan), create `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and initialize `.exec-plans/<YYYYMMDD>-<slug>/report.md`.

### `plan.md` structure

Write for an executor with zero memory of this conversation:

```markdown
# Plan: <Short Action Title>

- Status: READY
- Scope: `<exact files, directories, or modules allowed to change>`
- Non-Goals: `<explicit areas, behaviors, or refactors to leave untouched>`

## Purpose & Big Picture

<User-visible goal, motivation, and expected observable behavior.>

## Durable Decisions

- <Locked architectural invariants, interfaces, data shapes, or constraints that must not drift.>

## Vertical Slices

1. **<Slice title>**: <End-to-end verifiable change with exact file paths and concrete behavior.>
   - Verify: `<command or check for this slice>`
2. **<Slice title>**: ...

## Verification (Definition of Done)

Run and pass all checks before marking `DONE`:

- `<exact test / typecheck / build / lint command>`

## Executor Rules

- Treat `plan.md` as read-only; write all progress, deviations, and evidence to sibling `report.md`.
```

Prefer **vertical slices** (tracer bullets that cut cleanly through the affected layers and verify independently) over horizontal layer-by-layer task lists.

### Parallel tracks (optional, for large plans)

Keep the default single-track layout (`plan.md` + `report.md`) for small and medium tasks. Switch to parallel tracks only when a large plan splits cleanly into independent modules with **disjoint file ownership**:

1. **Foundation** (optional, sequential): shared types, schemas, interfaces, or scaffolding that parallel tracks depend on. Complete and commit this stage on the base branch before creating parallel worktrees.
2. **Parallel Tracks** (`track-a`, `track-b`, ...): for each track, specify an exclusive `Owned Scope` (no overlapping files across tracks), concrete vertical slices, and track-local `Verify` commands. Put shared contracts in `Durable Decisions`.
3. **Integration** (sequential, after merging all tracks): cross-track wiring, merge-conflict guidance if any, and the full `Verification (Definition of Done)`.

In parallel mode, initialize per-track report skeletons at `reports/<track-id>.md` and `reports/integration.md` (using the same report structure below, scoped to each track's slices) instead of a single `report.md`. Also ensure repo-root `.worktreeinclude` contains `.exec-plans/` (create it if missing, or append `.exec-plans/` without altering existing lines); if `.worktreeinclude` was newly created and is not already ignored by Git, append `.worktreeinclude` to `.git/info/exclude` so it does not pollute `git status`.

### `report.md` skeleton

Initialize sibling `report.md` so the executor writes into a consistent structure:

```markdown
# Execution Report: <Short Action Title>

- Status: NOT_STARTED
- Plan: `plan.md`

## Progress

- [ ] 1. <Slice 1 title>
- [ ] 2. <Slice 2 title>

## Surprises & Discoveries

- None yet.

## Decision Log

- None yet.

## Outcomes & Retrospective

- Pending execution.
```

## 3. Handoff to the user

Confirm the plan and report file(s) exist under `.exec-plans/<YYYYMMDD>-<slug>/` and no implementation files were modified. Reply with:

1. A brief summary of scope, durable decisions, and clickable paths to `plan.md` and the initialized report file(s).
2. Copy-paste prompt(s) in Simplified Chinese ready for fresh executor session(s):

- **Default (single-track)**:

```text
请执行 .exec-plans/<YYYYMMDD>-<slug>/plan.md，并在执行过程中更新 .exec-plans/<YYYYMMDD>-<slug>/report.md。
```

- **Parallel tracks**:
  - Confirm repo-root `.worktreeinclude` includes `.exec-plans/` (for manual `git worktree add`, note that `.exec-plans/` must still be copied or read from the main checkout). If a `Foundation` stage exists, note that it must be completed and committed on the base branch first.
  - Provide one copy-paste prompt per parallel track:

```text
请仅执行 .exec-plans/<YYYYMMDD>-<slug>/plan.md 中的 <track-id>（严格限定在该轨 Owned Scope 内），在当前 worktree 中更新 .exec-plans/<YYYYMMDD>-<slug>/reports/<track-id>.md；验收通过后在当前 worktree 提交本轨改动，并在回复中给出分支名或 commit SHA 及精简结果摘要。
```

  - Provide one copy-paste prompt for the integration/merge session (run in the local checkout on the target branch by default, or in a single dedicated integration worktree if the local checkout has unrelated uncommitted work):

```text
请在当前目标分支中整合 .exec-plans/<YYYYMMDD>-<slug>/plan.md 各并行轨道的提交（<track-id>: <分支名或 commit SHA>），完成 Integration 阶段并运行全部 Definition of Done 校验，最后更新 .exec-plans/<YYYYMMDD>-<slug>/reports/integration.md。提交或合并信息请按实际代码改动规范命名，不要出现 wave/track/slice 等内部任务代号。
```

This branch is complete when `plan.md` is self-contained, report file(s) are initialized, and the handoff prompt(s) are delivered.
