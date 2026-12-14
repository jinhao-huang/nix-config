# Dispatch Branch

Orchestrate execution of an approved `.exec-plans/<task-id>/plan.md` through delegated workers, objective review, bounded revisions, and safe landing. For a single-track in-session run with no delegated workers, skip this branch and follow [execute.md](execute.md) directly (optionally on a dedicated local branch `exec/<task-id>/task` to keep build caches warm).

## 1. Resolve topology and backend

1. Read `.exec-plans/<task-id>/plan.md` and pick the lightest topology that fits:
   - **Sequential in-place**: sequential native subagents sharing the main checkout (prefer local branch `exec/<task-id>/task`) when no concurrent session is active and build caches or simple slice order favor in-place execution.
   - **Isolated single-track**: one isolated worktree worker on `exec/<task-id>/task`.
   - **Parallel tracks**: 2+ concurrent isolated worktree workers (`exec/<task-id>/<track-id>`) plus a sequential `Integration` pass (`exec/<task-id>/integrate`); load [parallel.md](parallel.md).
2. Resolve the worker backend:
   - **Fast path**: in-harness native subagents on the inherited/default model with no elevated permissions launch immediately after plan approval. Default to lightweight 1:1 subagents; reserve heavier team/swarm modes only for explicit user requests or active swarm sessions.
   - **Conditional dispatch skill**: load [agent-dispatch](../agent-dispatch/SKILL.md) whenever using an external CLI, a non-default or heterogeneous model, elevated permissions, or when the current harness lacks native worktree isolation for isolated/parallel writes (such as Codex `spawn_agent`).

## 2. Prepare workspaces and dispatch

Never let two writers share a workspace, and never edit, rebase, or build in the main checkout while isolated worktrees are active.

1. Record `<target-branch>` and `<base-commit>` SHA (after landing any approved base-branch stub or `Foundation` commit), and set main-repo `.exec-plans/<task-id>/report.md` to `Status: IN_PROGRESS`.
2. Prepare and launch workers asynchronously (wait reactively; retain handles or `session_id` + log paths):
   - **Sequential in-place**: switch the clean main checkout to `exec/<task-id>/task` when branching, and dispatch one writer at a time sharing the checkout (keeping `report.md` coordinator-owned).
   - **Harness-native isolated worktrees** (prefer shared-storage workspaces such as `Workspace: "share"` or `isolation: "worktree"`): instruct the worker to checkout `exec/<task-id>/<role>` off `<base-commit>` first; **inline `plan.md` (or track contract)** and pass the absolute path to `~/.agents/skills/exec-plan/execute.md` because git-ignored `.exec-plans/` is absent there. If builds/tests require git-ignored local files (`.worktreeinclude`, `.env`), pass their main-checkout paths so the worker copies them before verifying (or use an external worktree / in-place run if sandboxed).
   - **External CLI worktrees**: provision via [agent-dispatch](../agent-dispatch/SKILL.md), copying only read-only `plan.md` (never `report.md`) and any `.worktreeinclude` files into each worktree.
   - Instruct every worker to follow [execute.md](execute.md) (including its structured handoff) and never edit `report.md`.

## 3. Review and bounded revision loop

As each worker finishes:

1. If a harness-native worker ran in a standalone clone and main-repo `exec/<task-id>/<role>` is absent or does not match the worker's reported head SHA, force-fetch it first (`git fetch <worktree-path> +exec/<task-id>/<role>:exec/<task-id>/<role>`).
2. Inspect actual Git state (`git diff <base-commit>..exec/<task-id>/<role>`, commit log, verification output) following [review.md](review.md). For substantial tracks or final diffs, optionally delegate a read-only pass of [review.md](review.md) to a fresh read-only subagent, then cross-check findings against Git state.
3. If review returns confirmed findings, send them inline to the existing worker (`send_message` or CLI resume) to fix on `exec/<task-id>/<role>`, folding review churn into owning commits where practical. Cap autonomous revisions at **2 rounds** per task/track; if unresolved or `BLOCKED`, set `report.md` to `Status: BLOCKED`, keep affected workers/worktrees/logs intact, and escalate.
4. Once the handoff passes review, update main-repo `report.md` (`Progress`, `Decision Log`, `Surprises & Discoveries`).

## 4. Integrate, safely land, and clean up

1. **Finalize branch in isolation**: parallel plans run `Integration` per [parallel.md](parallel.md) onto `exec/<task-id>/integrate` and route it through Step 3 review/revision before landing. Let `<final-branch>` be `exec/<task-id>/task` or `exec/<task-id>/integrate`. Inside the isolated worktree (message/resume the still-live worker for harness-managed worktrees), fold any trial-and-error commits into clean logical units; if `<target-branch>` advanced, rebase `<final-branch>` onto `<target-branch>` in the worktree and re-run the full `Verification (Definition of Done)`. Re-fetch `+<final-branch>:<final-branch>` if the worktree is a standalone clone.
2. **Safe landing**:
   - If `<target-branch>` is checked out cleanly (`git status --porcelain` empty) and the user did not request branch-only / PR mode: run `git -C <checkout> merge --ff-only <final-branch>`. (If `<target-branch>` moved during verification, rebase and re-verify in the worktree once; if it moved again, leave `<final-branch>` intact and escalate.)
   - Otherwise (dirty main checkout, `<target-branch>` not checked out, or branch-only / PR mode): do not touch the main checkout; keep `<final-branch>` intact and report the ready `git merge --ff-only <final-branch>` command.
   - *(For sequential in-place execution on `exec/<task-id>/task`, switch back to `<target-branch>` and fast-forward or preserve the branch without removing the main checkout.)*
3. **Update `report.md`**: record `Status: DONE` and complete `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` (noting any preserved branch).
4. **Land-before-kill cleanup**: confirm `<final-branch>` exists in main-repo Git refs and is landed or preserved **before** killing/releasing harness-managed workers (killing deletes their worktree). Then release workers, remove coordinator-managed worktrees and temp logs, run `git worktree prune`, delete `<final-branch>` with `git branch -d` (only when landed), and delete integrated track branches per [parallel.md](parallel.md). On failure, `BLOCKED`, or escalation, preserve affected workers, worktrees, logs, and branches.

## 5. Report to the user

Deliver a concise report with: status and delivered behavior, final commits and accepted deviations, fresh verification results, landing/cleanup outcome (or ready `git merge --ff-only` / takeover details), and a note that `report.md` is `DONE` so `.exec-plans/<task-id>/` can be deleted anytime.
