# Parallel Tracks Reference

Load only when a large plan splits into 2+ independent concurrent modules.

## Planning parallel tracks

- **Default to contract-first (zero `Foundation`)**: lock shared interfaces, data shapes, and path conventions in `Durable Decisions` so tracks launch immediately using minimal local stubs, leaving cross-track wiring to `Integration`.
  - Introduce a sequential `Foundation` step only when shared infrastructure (schema migration, build/dependency overhaul, core runtime change) blocks tracks from compiling or testing.
  - If tracks only need a tiny pure-type contract stub to compile, offer to commit it on the base branch right after plan approval instead of running a separate `Foundation` session.
- **Per-track sections (`track-a`, `track-b`, ...)**: define `Primary Ownership` (module/feature responsibility, not a rigid file whitelist), `Codebase Context & Touchpoints`, `Suggested Vertical Slices`, and scoped track-local `Verify` commands that pass without sibling tracks.
- **`Integration` stage**: runs sequentially after all tracks pass review to combine track commits, reconcile overlaps per `Durable Decisions`, finish cross-track wiring, and run the full `Verification (Definition of Done)`.

## Executing a parallel track

- Center edits in `Primary Ownership`. If a minimal additive edit outside `Primary Ownership` is genuinely needed to compile or verify, make it instead of stopping with `BLOCKED` and call it out in the handoff reply so `Integration` can reconcile cleanly.
- Commit each verified slice on `exec/<task-id>/<track-id>` and deliver the structured handoff from [execute.md](execute.md).

## Orchestrating, integrating, and cleaning up

- Launch all independent tracks concurrently in isolated worktrees (`exec/<task-id>/<track-id>`). Review each track as it finishes while siblings keep running, updating main-repo `report.md` `Progress`.
- After every track passes review, run `Integration` in a dedicated isolated worktree on `exec/<task-id>/integrate` off current `<target-branch>` `HEAD`: integrate each accepted track's full commit range (`<base-commit>..exec/<task-id>/<track-id>`, preferring linear `cherry-pick` or `merge` as appropriate), reconcile spillover edits, finish cross-track wiring, and run the full `Verification (Definition of Done)`.
- After `<final-branch>` (`exec/<task-id>/integrate`) is landed or preserved, delete integrated track branches (`git branch -d`, or `-D` only after confirming cherry-picked track changes are present in `<target-branch>` or `<final-branch>`).
