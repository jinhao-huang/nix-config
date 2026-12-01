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

Confirm both files exist under `.exec-plans/<YYYYMMDD>-<slug>/` and no implementation files were modified. Reply with:

1. A brief summary of scope, durable decisions, and clickable paths to `plan.md` and `report.md`.
2. A single copy-paste prompt in Simplified Chinese ready for a fresh executor session:

```text
请执行 .exec-plans/<YYYYMMDD>-<slug>/plan.md，并在执行过程中更新 .exec-plans/<YYYYMMDD>-<slug>/report.md。
```

This branch is complete when `plan.md` is self-contained, `report.md` is initialized, and the handoff prompt is delivered.
