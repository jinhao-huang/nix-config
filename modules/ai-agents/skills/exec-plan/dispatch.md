# Dispatch Branch

Orchestrate execution of an approved `.exec-plans/<task-id>/plan.md` (where `<task-id>` is `<YYYYMMDD>-<slug>`) through a single coordinator loop: select the best-fit worker backend, isolate execution in Git worktrees, review actual Git output, run bounded revision passes, and land the verified result safely.

Keep this protocol harness-agnostic: discover native capabilities from the coordinator's active tool schemas and external CLI flags from `<cli> --help`, using [runners.md](runners.md) only as a lookup cache.

## 1. Resolve backend, model, and runtime policy

1. Read `.exec-plans/<task-id>/plan.md` to determine whether the plan is **single-track** or **parallel tracks**, whether a `Foundation` stage or base-branch contract stub must land before worktrees branch off, whether any track needs elevated permissions beyond workspace-write sandboxing (such as network installs or host-level GUI/browser tools), and whether the user requested **branch-only / PR landing** (default: safe fast-forward landing onto the target branch) or **in-place single-track execution** (default: isolated worktree).
2. Map the target execution backend onto the six orchestration primitives in [runners.md](runners.md) by choosing between two transport classes:
   - **In-Harness Native Backend** (executing within the current harness): inspect the coordinator's active tool schemas to check whether the harness provides a native agent-spawning tool with **isolated worktree/branch workspace support**.
     - **Supported**: default to the harness's lightweight 1:1 subagent tool for single-track and standard parallel tracks. Use a heavier team/swarm orchestration tool (if the harness offers one) only when the user explicitly requests it, is already in an active team/swarm session, or explicitly asks for a capability only that mode provides—never launch a heavy team/swarm mode unprompted.
     - **Unsupported** (no native agent tool, or native subagents share the parent workspace without worktree isolation): do not use workspace-sharing subagents for parallel tracks or concurrent multi-session isolation; route to the **External CLI Backend** (invoking either the current tool's own headless CLI or another CLI) unless the user explicitly requested single-track in-place execution with no concurrent sessions.
   - **External CLI Backend** (any headless worker CLI invoked via shell): use for cross-harness / cross-model dispatch, when the current harness lacks native worktree-isolated subagents, or when CLI-level model/profile/reasoning controls are needed. Consult [runners.md](runners.md) or `<cli> --help`.
   - Because both backends commit onto `exec/<task-id>/<role>` in the shared Git repository, individual parallel tracks may even use different backends when helpful.
3. Confirm the backend (current harness vs external CLI), model/profile choice, and any elevated permissions before dispatching:
   - **Fast path**: if the user already specified both backend/CLI and model/profile (including explicitly saying to use the default) and no elevated permissions are needed, proceed immediately without asking again.
   - **Single-shot confirmation**: if the backend, model/profile, or elevated permissions remain unspecified, first inspect the target backend's available model options or local default config when readable so you can display the active default, then ask **once** in a single concise prompt. For parallel tracks with noticeably uneven complexity, optionally note which tracks are heavier vs routine so the user can assign per-track models if desired. Never hardcode model names or dispatch with an unconfirmed model.

## 2. Prepare isolated workspaces

Keep all implementation, conflict resolution, integration, and verification inside task-isolated Git worktrees so concurrent sessions never race on the main checkout or `.git/index`.

1. Record `<repo>` (basename of the repository root; disambiguate with a short suffix only if another repo collides), `<task-id>`, `<target-branch>`, and `<base-commit>` SHA (after landing any required `Foundation` or approved contract stub).
2. Update the main repo's `.exec-plans/<task-id>/report.md` to `Status: IN_PROGRESS` before launching workers so concurrent planning sessions immediately see this task is active.
3. Prepare isolated workspace(s) following the `exec/<task-id>/<role>` contract in [SKILL.md](SKILL.md):
   - **External CLI Backend (coordinator-managed worktrees)**:
     - Create worktree(s) off `<base-commit>` at the contract path (`<role> = task` for single-track; `<role> = <track-id>` for parallel tracks). Run directly in the main checkout **only** when the user explicitly requests in-place single-track edits or heavy non-relocatable build caches make a worktree impractical (and no concurrent session is active there).
     - Copy `.exec-plans/<task-id>/` into each created worktree at the same relative path `.exec-plans/<task-id>/`. Because `.exec-plans/` is git-ignored, this keeps `git status` clean while letting any sandboxed worker CLI read `plan.md` inside its own working root.
     - If repo-root `.worktreeinclude` exists and lists additional git-ignored files needed for builds or tests (such as local env files), copy those into each worktree as well (skipping `.exec-plans/`, already copied above).
   - **In-Harness Native Backend (harness-managed worktrees)**:
     - Do not run `git worktree add` manually—Step 3 provisions each worker's isolated worktree/share workspace at spawn time and instructs the worker to run `git checkout -b exec/<task-id>/<role> <base-commit>` as its first Git step.
     - Because git-ignored `.exec-plans/<task-id>/` may be absent inside a harness-managed worktree and sandboxes may isolate the parent checkout, prepare the self-contained plan (or assigned track contract, `Durable Decisions`, `Non-Goals`, and `Verification`) to pass inline in the Step 3 prompt instead of assuming `.exec-plans/` is readable there.

## 3. Dispatch asynchronously

1. Compose each worker prompt so the worker follows [execute.md](execute.md) and clearly receives:
   - The execution contract (`.exec-plans/<task-id>/plan.md` for coordinator-managed worktrees, or the inline self-contained contract for harness-managed worktrees), assigned `<track-id>` if parallel, and target branch `exec/<task-id>/<role>` off `<base-commit>`.
   - Instruction to run all applicable verification checks, commit verified changes on `exec/<task-id>/<role>` using repository commit conventions, and return a concise structured handoff: **branch name and commit SHA**, **changed files** (highlighting any edits outside `Primary Ownership` for parallel tracks), **material decisions or surprises**, and **exact verification commands and observed results**.
   - For coordinator-managed single-track worktrees, instruct the worker to maintain sibling `report.md`; for parallel tracks and harness-managed native workers, collect the structured reply and update the main repo's `report.md` from the coordinator.
2. Launch independent workers concurrently and wait reactively—never busy-poll or `sleep` in a loop:
   - **In-Harness Native Backend**: spawn each worker asynchronously with its isolated worktree option and confirmed model; retain its worker/conversation handle for revision turns and post-landing cleanup.
   - **External CLI Backend**: invoke the worker CLI directly in the background with simple, prefix-matchable arguments; capture full stdout/stderr to a log file and isolate the final reply (output-file flag or parsed event) plus any returned `session_id`; set a generous stall-check timeout notification when supported.

## 4. Review and bounded revision loop

As each worker finishes:

1. Inspect outcome/exit status, structured reply, and **actual Git state** (`git diff <base-commit>..exec/<task-id>/<role>` or reported commit SHA, commit log, and for coordinator-managed worktrees `git -C <worktree> status --short`), following [review.md](review.md).
2. Handle failures or `BLOCKED` replies pragmatically:
   - If caused by a coordinator setup issue (for example a missing copied env/config file), fix the setup and re-run.
   - Otherwise update main repo `.exec-plans/<task-id>/report.md` to `Status: BLOCKED`, keep the affected worker/worktree intact, and escalate to the user with the failure evidence, branch/worktree location, and session/log details.
3. If review finds issues that need revision:
   - Write concrete findings to main repo `.exec-plans/<task-id>/review.md` (and copy the updated `review.md` into the worker's worktree for coordinator-managed worktrees).
   - Send a targeted revision prompt referencing the findings (inlining the findings for harness-managed workers) and instructing the worker to commit the fixes on `exec/<task-id>/<role>` and return the updated commit SHA and verification summary:
     - **In-Harness Native Backend**: send directly to the live worker via its native messaging/resume tool.
     - **External CLI Backend**: prefer CLI session resume with the captured `session_id`; if resume is unsupported or fails, run a fresh non-interactive pass in the same worktree with `plan.md` and `review.md`.
   - Cap autonomous revision loops at **2 rounds** per track/task. If unresolved issues remain after 2 rounds, update main repo `report.md` to `Status: BLOCKED` and escalate to the user instead of looping indefinitely.

## 5. Integrate, verify, safely land, and clean up

Never edit files, resolve merge conflicts, or run builds in the main checkout (outside an explicit single-track in-place exception).

1. **Complete verification inside an isolated worktree**:
   - **Single-track (worktree)**: confirm all verified changes are committed on `exec/<task-id>/task` with fresh passing `Verification (Definition of Done)` evidence. (If executed in-place by explicit exception, verify `report.md` directly and skip the worktree landing/cleanup steps below.)
   - **Parallel tracks**: review completed tracks as they arrive while sibling tracks still run. Once all tracks pass review, run the `Integration` pass in a dedicated isolated integration workspace on branch `exec/<task-id>/integrate` off current `<target-branch>` `HEAD` (using either a harness-managed isolated integration worker or a coordinator-created integration worktree with `.exec-plans/<task-id>/` and any `.worktreeinclude` files copied in): integrate all accepted track commits (`cherry-pick` or `merge`), reconcile overlapping or spillover edits per `Durable Decisions`, finish cross-track wiring, commit on `exec/<task-id>/integrate`, and run the full `Verification (Definition of Done)`.
2. **Rebase onto latest `<target-branch>` and re-verify inside the worktree**:
   - Let `<final-branch>` be `exec/<task-id>/task` (single-track) or `exec/<task-id>/integrate` (parallel).
   - If `<target-branch>` has advanced since `<final-branch>` diverged, rebase `<final-branch>` onto `<target-branch>` inside its isolated worktree (for a still-live harness-managed worker, message it to rebase and re-verify in place), resolve any conflicts there, and re-run the full `Verification (Definition of Done)` before attempting to land.
3. **Safe fast-forward landing** (skip lock/landing if the user requested branch-only / PR mode and treat as Case 3):
   - Acquire a lightweight repo-local lock with `mkdir <git-common-dir>/exec-plan-land.lock` to serialize concurrent landings (always release with `rmdir` when done; if the lock already exists and appears stale, inspect and warn before removing).
   - While holding the lock:
     - Check that `<target-branch>` is still an ancestor of `<final-branch>`. If another session advanced `<target-branch>` during verification, release the lock, return to Step 5.2 (rebase + re-verify in the worktree), and retry (cap at **2 landing retries**, then leave `<final-branch>` intact and escalate).
     - **Case 1 — `<target-branch>` is not checked out in any worktree**: fast-forward the ref directly (`git fetch . <final-branch>:<target-branch>`), touching no working tree.
     - **Case 2 — `<target-branch>` is checked out in a clean checkout (typically the main checkout, `git status --porcelain` empty)**: run `git -C <checkout> merge --ff-only <final-branch>`.
     - **Case 3 — `<target-branch>`'s active checkout has uncommitted changes (or user requested branch-only / PR mode)**: do not touch that checkout or `<target-branch>`; keep the verified, rebased `<final-branch>` intact for manual merge or PR.
   - Release the lock.
4. **Sync `report.md` to the main repo**:
   - Ensure main repo `.exec-plans/<task-id>/report.md` records `Status: DONE` along with complete `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` (copied from a coordinator-managed worktree or populated from the worker's structured handoff; if Case 3 kept `<final-branch>` unmerged, note the ready branch name in `Outcomes & Retrospective`).
5. **Clean up by final state**:
   - For harness-managed workers, always complete landing (or confirm Case 3 branch preservation) **before** killing/releasing the worker—releasing the worker removes its worktree and frees the checked-out branch so local branch deletion succeeds.
   - **Landed onto `<target-branch>`**: release/kill any harness-managed task workers and remove any coordinator-managed task worktrees (`git worktree remove`); delete `<final-branch>` with safe lowercase `git branch -d` (confirming it is merged); delete integrated track branches (`git branch -d`, or `-D` only if integrated via `cherry-pick` after verifying all track changes are in `<target-branch>`); run `git worktree prune`; `rmdir` any empty coordinator task directory `.../exec-plans/worktrees/<repo>/<task-id>`.
   - **Verified on branch (Case 3)**: release/kill all intermediate and final harness-managed workers and remove all coordinator-managed worktrees (commits remain safely on `<final-branch>`); delete integrated track branches (same `-d` / cherry-pick check against `<final-branch>`); run `git worktree prune` and `rmdir` any empty task directory; **preserve `<final-branch>`**.
   - **Failed, `BLOCKED`, or escalated**: keep the affected worker(s), worktree(s), and branch(es) intact so the user can inspect or take over.

## 6. Report to the user

Deliver a concise final report containing:

1. Overall status (`DONE`, `BLOCKED`, or escalated) and delivered behavior against `Purpose & Big Picture`.
2. Final commit(s) / changed files and any accepted deviations from `Decision Log` or worker handoffs.
3. Fresh verification commands run and observed results.
4. Landing and cleanup outcome:
   - If landed on `<target-branch>`: confirm temporary workers, worktrees, and branches were cleaned up.
   - If left on `<final-branch>` (dirty main checkout or branch-only mode): provide the branch name and ready-to-run `git merge --ff-only <final-branch>` command.
   - For any paused, blocked, or escalated worker: report its preserved worker/worktree location, interactive takeover command (if supported), and manual cleanup steps.
5. When `DONE`, note that `.exec-plans/<task-id>/report.md` is marked `DONE` (ignored by future planning scans) and the directory can be deleted anytime.
