# Review Branch

Verify execution progress or completed work against objective repository state, never relying on `report.md` alone.

## 1. Gather three-way ground truth

For the target `.exec-plans/<YYYYMMDD>-<slug>/` directory:

1. Read `plan.md` (original goal, `Scope`, `Non-Goals`, `Durable Decisions`, `Verification`).
2. Read `report.md` (claimed `Status`, `Progress`, `Surprises & Discoveries`, `Decision Log`, `Outcomes & Retrospective`).
3. Inspect actual repository state: `git status --short`, tracked diff (`git diff HEAD` or the relevant commit range), and relevant untracked files (`git ls-files --others --exclude-standard`).

Keep implementation source files read-only during review unless the user explicitly asks you to fix them.

## 2. Assess by mode

### Progress check (`IN_PROGRESS` or mid-flight inquiry)

- Cross-check checked items in `Progress` against `git diff --stat` and untracked files.
- Surface any early scope drift, surprises, or decisions that need user input.
- Report current progress concisely and state whether execution can continue as planned.

### Completion or blocker review (`DONE`, `BLOCKED`, or acceptance check)

- Load and follow the [code-review skill](../code-review/SKILL.md) using `plan.md` as the primary spec, evaluating both **Standards** and **Spec** axes.
- Verify specifically:
  - **Scope & Non-Goals**: every touched file belongs to `Scope` and `Non-Goals` were respected.
  - **Durable Decisions & Deviations**: every entry in `Decision Log` (and any undocumented deviation seen in the diff) is justified and consistent with the architecture.
  - **Verification Integrity**: every Definition of Done command actually ran with concrete passing output and tests were not weakened. Re-run key checks (or perform UI/browser verification when applicable) if evidence is missing, stale, or doubtful.

## 3. Deliver verdict

- **Accepted**: report the verified status, summarize any accepted deviations from `Decision Log`, note any validation limits, and mention that `.exec-plans/<YYYYMMDD>-<slug>/` can be deleted once changes are committed.
- **Needs revision**: write `.exec-plans/<YYYYMMDD>-<slug>/review.md` containing only confirmed findings (severity, file/line, violated requirement or standard, concrete fix, and required re-verification), and provide a single copy-paste prompt for the next executor pass:

```text
Address every finding in .exec-plans/<YYYYMMDD>-<slug>/review.md while honoring .exec-plans/<YYYYMMDD>-<slug>/plan.md, then update .exec-plans/<YYYYMMDD>-<slug>/report.md with fresh verification evidence.
```

Completion requires a verdict grounded in actual Git state and verification evidence, with every unrun check or residual gap stated plainly.
