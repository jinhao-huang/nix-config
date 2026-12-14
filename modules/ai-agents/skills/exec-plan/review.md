# Review Branch

Verify execution progress or completed work against objective Git state, never relying on `report.md` or worker replies alone. Keep this pass strictly **read-only**: do not edit code, write `review.md` or temp diff files, or spawn nested subagents.

## 1. Gather three-way ground truth

1. Read `.exec-plans/<task-id>/plan.md` (or the inline contract) and sibling `report.md` or worker handoff summary when present.
2. Inspect actual Git state directly via read-only commands (`git status --short`, `git log`, `git diff`, `git ls-files --others --exclude-standard`)—including inside read-only subagents such as Antigravity `research`.
3. **Unmerged branch guard**: when reviewing an unmerged branch (`exec/<task-id>/<role>`) from the main checkout, inspect branch file contents via `git diff <base>..<branch>` and `git show <branch>:<path>` rather than reading working-tree files from another branch.

## 2. Assess by mode

- **Progress check** (`IN_PROGRESS` or mid-flight inquiry): cross-check claimed progress against `git diff --stat` and untracked files, flag drift from `Durable Decisions` / `Non-Goals` or decisions needing user input, and state whether execution can continue.
- **Completion or blocker review** (`DONE`, `BLOCKED`, or track acceptance): evaluate both axes independently:
  - **Spec & Verification**: every touched file serves `Purpose & Big Picture` and respects `Non-Goals` (minimal caller/export edits outside the default path or `Primary Ownership` are acceptable); `Durable Decisions` held and deviations are justified; every required check (`Verify` or full `Verification (Definition of Done)`) has fresh passing evidence and tests were not weakened. Report missing, stale, or doubtful checks as findings for the coordinator or worker to run in the isolated workspace rather than running builds in a read-only checkout.
  - **Standards & Correctness**: check changed code for defects, repository `AGENTS.md`/`CLAUDE.md` violations, and concrete maintainability issues (do not flag unrelated pre-existing code as regressions; verify every claim against actual code and mark uncertainty explicitly).

For a deep standalone final review of a large branch or PR from a top-level session, optionally invoke [code-review](../code-review/SKILL.md) with `plan.md` as the spec.

## 3. Deliver verdict

- **Accepted**: confirm verified status, summarize accepted deviations and any validation limits, and confirm track acceptance (parallel) or readiness for `Status: DONE` in main-repo `report.md` (single-track / `Integration`).
- **Needs revision**: return only confirmed findings inline (severity, `file:line`, violated requirement or standard, concrete fix, and required re-verification) so the coordinator or active session can run the revision pass.
