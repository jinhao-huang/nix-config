# Review Branch

Verify execution progress or completed work against objective repository state, never relying on `report.md` or handoff summaries alone.

## 1. Gather three-way ground truth

For the target `.exec-plans/<YYYYMMDD>-<slug>/` directory:

1. Read `plan.md` (`Purpose & Big Picture`, `Non-Goals`, `Durable Decisions`, `Suggested Vertical Slices` / per-track `Primary Ownership`, `Verification`).
2. Read `report.md` when present (for single-track or `Integration` passes), and any parallel-track handoff summary provided in the conversation.
3. Inspect actual repository state: `git status --short`, tracked diff (`git diff HEAD`, `git diff <base>..HEAD`, or the target track commit), and relevant untracked files (`git ls-files --others --exclude-standard`).

Keep implementation source files read-only during review unless the user explicitly asks you to fix them.

## 2. Assess by mode

### Progress check (`IN_PROGRESS` or mid-flight inquiry)

- Cross-check claimed progress against `git diff --stat` and untracked files.
- Surface any drift from `Durable Decisions` or `Non-Goals`, unexpected surprises, or decisions that need user input.
- Report current progress concisely and state whether execution can continue as planned.

### Completion or blocker review (`DONE`, `BLOCKED`, or acceptance check)

- Load and follow the [code-review skill](../code-review/SKILL.md) using `plan.md` as the primary spec, evaluating both **Standards** and **Spec** axes.
- Verify specifically:
  - **Intent & Non-Goals**: every touched file is justified by `Purpose & Big Picture`, and `Non-Goals` were respected. Treat minimal, well-reasoned edits outside the default path or `Primary Ownership` (such as caller fixes, exports, or small compatibility tweaks) as acceptable rather than scope violations.
  - **Durable Decisions & Deviations**: hard invariants in `Durable Decisions` held, and every documented or observed deviation from the default path is justified and consistent with the architecture.
  - **Verification Integrity**: every applicable check (scoped track-local `Verify` for per-track review, or full `Verification (Definition of Done)` after single-track/integration) actually ran with fresh passing output; tests were not weakened to hide failures, and any updated test assertions correspond to intentional behavior changes. Re-run key checks (or perform UI/browser verification when applicable) if evidence is missing, stale, or doubtful.

## 3. Deliver verdict

- **Accepted**: report the verified status, summarize any accepted deviations from `Decision Log` or track handoffs, note any validation limits, and confirm `report.md` is `Status: DONE` (noting that `.exec-plans/<YYYYMMDD>-<slug>/` can be deleted once changes are committed).
- **Needs revision**: write `.exec-plans/<YYYYMMDD>-<slug>/review.md` containing only confirmed findings (severity, file/line, violated requirement or standard, concrete fix, and required re-verification), and provide a single copy-paste prompt in Simplified Chinese for the next executor pass (when running under [dispatch.md](dispatch.md), send the revision pass directly to the worker instead of waiting on manual copy-paste):

```text
请在遵循 .exec-plans/<YYYYMMDD>-<slug>/plan.md 的前提下，逐项修复 .exec-plans/<YYYYMMDD>-<slug>/review.md 中的所有问题，并用新的验证结果更新 .exec-plans/<YYYYMMDD>-<slug>/report.md。
```

(When revising an unmerged task or parallel track inside an isolated worktree, adjust the prompt to commit the fixes in that worktree and reply with the updated commit SHA and verification summary.)

Completion requires a verdict grounded in actual Git state and verification evidence, with every unrun check or residual gap stated plainly.
