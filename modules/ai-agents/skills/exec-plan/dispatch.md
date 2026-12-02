# Dispatch Branch

Orchestrate execution of an approved `.exec-plans/<task-id>/plan.md` (where `<task-id>` is `<YYYYMMDD>-<slug>`) by dispatching non-interactive external worker CLI session(s), reviewing actual Git output, running bounded revision passes when needed, and integrating the result.

Keep this protocol harness-agnostic: never assume a specific coordinator or worker CLI. Map concrete flags through [runners.md](runners.md) or `<cli> --help`.

## 1. Resolve worker CLI, model, and runtime policy

1. Read `.exec-plans/<task-id>/plan.md` to determine whether the plan is **single-track** or **parallel tracks**, whether a `Foundation` stage or base-branch contract stub must land before worktrees branch off, whether any track needs elevated worker permissions beyond standard workspace-write sandboxing (such as network installs or host-level browser/GUI tools), and whether the user requested **branch-only / PR landing** (default: safe fast-forward landing onto the target branch) or **in-place single-track execution** (default: isolated worktree).
2. Read [runners.md](runners.md) to map the target worker CLI onto the six orchestration primitives (non-interactive run, working directory, permission/sandbox policy, structured capture, optional session resume, and optional model/profile selection). For any unlisted CLI—or when installed flags differ—inspect `<cli> --help` directly.
3. Confirm the worker CLI, model/profile choice, and any elevated permissions before dispatching:
   - **Fast path**: if the user already specified both the worker CLI and model/profile (including explicitly saying to use the CLI's default) and no elevated permissions are needed, proceed immediately without asking again.
   - **Single-shot confirmation**: if the CLI, model/profile, or elevated permissions remain unspecified, first inspect the target CLI's local default config when readable (for example `~/.codex/config.toml` for `codex`) so you can display its actual default model/profile/reasoning settings, then ask **once** in a single concise prompt. For parallel tracks with noticeably uneven complexity, optionally note which tracks are heavier vs routine so the user can assign per-track models if desired. Never hardcode model names or dispatch with an unconfirmed model.

## 2. Prepare isolated workspaces

Keep all implementation, conflict resolution, integration, and verification inside task-isolated Git worktrees so concurrent sessions never race on the main checkout or `.git/index`.

1. Record `<repo>` (basename of the repository root; disambiguate with a short suffix only if another repo collides), `<task-id>`, the target branch, and the base commit SHA (after landing any required `Foundation` or approved contract stub).
2. Update the main repo's `.exec-plans/<task-id>/report.md` to `Status: IN_PROGRESS` before launching workers so concurrent planning sessions immediately see this task is active.
3. Follow the worktree and branch naming contract in [SKILL.md](SKILL.md) (`exec/<task-id>/<role>` and `${XDG_STATE_HOME:-~/.local/state}/exec-plans/worktrees/<repo>/<task-id>/<role>`, or sibling `../<repo>.worktrees/<task-id>/<role>` when cross-filesystem or relative sibling-repo layout requires it).
4. Create worktree(s) off the recorded base commit:
   - **Single-track**: create one isolated worktree with `<role> = task` (`exec/<task-id>/task`). Run directly in the main checkout **only** when the user explicitly requests in-place edits or heavy non-relocatable build caches make a worktree impractical (and no concurrent session is active there).
   - **Parallel tracks**: create one isolated worktree per track (`<role> = <track-id>`). Do not integrate in the main checkout—Step 5 creates a dedicated integration worktree (`<role> = integrate`).
5. Copy `.exec-plans/<task-id>/` into each created worktree at the same relative path `.exec-plans/<task-id>/`. Because `.exec-plans/` is git-ignored, this keeps `git status` clean while letting any sandboxed worker CLI read `plan.md` inside its own working root.
6. If repo-root `.worktreeinclude` lists additional git-ignored files needed for builds or tests (such as local env files), copy those into each worktree as well (skipping `.exec-plans/`, already copied above).

## 3. Dispatch asynchronously

- Compose each worker prompt using the corresponding Simplified Chinese handoff prompt from [plan.md](plan.md#3-handoff-to-the-user) (referencing `.exec-plans/<task-id>/plan.md` and, for parallel tracks, the assigned `<track-id>`).
  - For a single-track worker running inside an isolated worktree (`exec/<task-id>/task`), explicitly instruct it to commit verified changes in that worktree (using the repo's commit conventions) before finishing so the branch is ready for rebase and fast-forward landing.
- Launch independent tracks concurrently in the background using the coordinator's async command runner.
  - Capture each worker's full stdout/stderr to a log file, and capture its final message (via output-file flag if supported, or parsed from the log) plus any returned `session_id` so raw event streams do not flood coordinator context.
  - Invoke the worker CLI directly with simple, prefix-matchable arguments rather than wrapping it in complex shell pipelines.
  - Set a generous stall-check timeout notification when supported, then end the turn and wait reactively—never busy-poll or `sleep` in a loop.

## 4. Review and bounded revision loop

As each worker finishes:

1. Inspect exit status, final reply, and **actual Git state** in the worker's directory (`git status --short`, commit SHA, `git diff <base>..HEAD`), following [review.md](review.md).
2. Handle non-zero exits or `BLOCKED` replies pragmatically:
   - If caused by a coordinator setup issue (for example a missing copied env/config file), fix the setup and re-run.
   - Otherwise update main repo `.exec-plans/<task-id>/report.md` to `Status: BLOCKED`, keep the affected worktree intact, and escalate to the user with the failure evidence, worktree path, and log/session details.
3. If review finds issues that need revision:
   - Write concrete findings to `.exec-plans/<task-id>/review.md` in the main repo and copy the updated `review.md` into the worker's worktree.
   - Send a targeted revision prompt referencing `review.md`:
     - Prefer the worker CLI's **session resume** primitive with the captured `session_id` to preserve worker context.
     - If the CLI does not support resume (or resume fails), run a fresh non-interactive pass in the same worktree/checkout with `plan.md` and `review.md`.
   - Cap autonomous revision loops at **2 rounds** per track/task. If unresolved issues remain after 2 rounds, update main repo `report.md` to `Status: BLOCKED` and escalate to the user instead of looping indefinitely.

## 5. Integrate, verify, safely land, and clean up

Never edit files, resolve merge conflicts, or run builds in the main checkout (outside an explicit single-track in-place exception).

1. **Complete verification inside the task's isolated worktree**:
   - **Single-track (worktree)**: confirm all verified changes are committed on `exec/<task-id>/task` and the worktree's `report.md` records fresh `Verification (Definition of Done)` output and `Status: DONE`. (If executed in-place by explicit exception, verify `report.md` directly and skip the worktree landing/cleanup steps below.)
   - **Parallel tracks**: once all tracks pass review (review completed tracks as they arrive while sibling tracks still run), create a dedicated integration worktree (`<role> = integrate`, branch `exec/<task-id>/integrate`) off the current `<target-branch>` `HEAD`, copy `.exec-plans/<task-id>/` and any `.worktreeinclude` files into it, and run the `Integration` pass there (as coordinator or via a final integration worker): integrate all accepted track commits (`cherry-pick` or `merge`), reconcile overlapping or spillover edits per `Durable Decisions`, finish cross-track wiring, commit on `exec/<task-id>/integrate`, run the full `Verification (Definition of Done)`, and update `report.md` to `Status: DONE`.
2. **Rebase onto latest `<target-branch>` and re-verify inside the worktree**:
   - Let `<final-branch>` be `exec/<task-id>/task` (single-track) or `exec/<task-id>/integrate` (parallel).
   - If `<target-branch>` has advanced since `<final-branch>` diverged, rebase `<final-branch>` onto `<target-branch>` inside the worktree, resolve any conflicts there, and re-run the full `Verification (Definition of Done)` before attempting to land.
3. **Safe fast-forward landing** (skip lock/landing if the user requested branch-only / PR mode and treat as Case 3):
   - Acquire a lightweight repo-local lock with `mkdir <git-common-dir>/exec-plan-land.lock` to serialize concurrent landings (always release with `rmdir` when done; if the lock already exists and appears stale, inspect and warn before removing).
   - While holding the lock:
     - Check that `<target-branch>` is still an ancestor of `<final-branch>`. If another session advanced `<target-branch>` during verification, release the lock, return to Step 5.2 (rebase + re-verify in the worktree), and retry (cap at **2 landing retries**, then leave `<final-branch>` intact and escalate).
     - **Case 1 — `<target-branch>` is not checked out in any worktree**: fast-forward the ref directly (`git fetch . <final-branch>:<target-branch>`), touching no working tree.
     - **Case 2 — `<target-branch>` is checked out in a clean checkout (typically the main checkout, `git status --porcelain` empty)**: run `git -C <checkout> merge --ff-only <final-branch>`.
     - **Case 3 — `<target-branch>`'s active checkout has uncommitted changes (or user requested branch-only / PR mode)**: do not touch that checkout or `<target-branch>`; keep the verified, rebased `<final-branch>` intact for manual merge or PR.
   - Release the lock.
4. **Sync `report.md` to the main repo**:
   - Copy the final `report.md` (with `Status: DONE`) into the main repo's `.exec-plans/<task-id>/report.md` so concurrent planning sessions no longer treat this task as active (if Case 3 kept `<final-branch>` unmerged, note the ready branch name in `Outcomes & Retrospective`).
5. **Clean up by final state**:
   - **Landed onto `<target-branch>`**: remove all task worktrees (`git worktree remove`), delete `<final-branch>` with safe lowercase `git branch -d` (confirming it is merged), delete integrated track branches (`git branch -d`, or `-D` only if integrated via `cherry-pick` after verifying all track changes are in `<target-branch>`), run `git worktree prune`, and `rmdir` the empty task directory `.../exec-plans/worktrees/<repo>/<task-id>`.
   - **Verified on branch (Case 3)**: remove all intermediate track worktrees, delete integrated track branches (same `-d` / cherry-pick check against `<final-branch>`), remove the final task/integration worktree directory (commits remain safely on `<final-branch>`), run `git worktree prune` and `rmdir` the empty task directory, and **preserve `<final-branch>`**.
   - **Failed, `BLOCKED`, or escalated**: keep the affected worktree(s) and branch(es) intact so the user can inspect or take over.

## 6. Report to the user

Deliver a concise final report containing:

1. Overall status (`DONE`, `BLOCKED`, or escalated) and delivered behavior against `Purpose & Big Picture`.
2. Final commit(s) / changed files and any accepted deviations from `Decision Log` or track handoffs.
3. Fresh verification commands run and observed results.
4. Landing and cleanup outcome:
   - If landed on `<target-branch>`: confirm temporary worktrees and branches were cleaned up.
   - If left on `<final-branch>` (dirty main checkout or branch-only mode): provide the branch name and ready-to-run `git merge --ff-only <final-branch>` command.
   - For any paused, blocked, or escalated worker: report its preserved worktree path, interactive takeover command (if supported via `session_id`), and manual cleanup command.
5. When `DONE`, note that `.exec-plans/<task-id>/report.md` is marked `DONE` (ignored by future planning scans) and the directory can be deleted anytime.
