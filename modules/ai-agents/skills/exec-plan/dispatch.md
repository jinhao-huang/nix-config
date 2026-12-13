# Dispatch Branch

Orchestrate execution of an approved `.exec-plans/<task-id>/plan.md` (where `<task-id>` is `<YYYYMMDD>-<slug>`) through a single coordinator loop: resolve the worker backend, isolate execution in Git worktrees, review actual Git output, run bounded revision passes, and land the verified result safely.

Load and follow the [agent-dispatch skill](../agent-dispatch/SKILL.md) (and its [runners.md](../agent-dispatch/runners.md)) for backend capability discovery, model/profile confirmation, async launch, output capture, and session resume. This branch layers `.exec-plans/` worktree contracts, parallel track orchestration, bounded review/revision, safe landing, and cleanup on top.

## 1. Resolve plan topology and worker backend

1. Read `.exec-plans/<task-id>/plan.md` to determine whether the plan is **single-track** or **parallel tracks**, whether a `Foundation` stage or base-branch contract stub must land before worktrees branch off, whether any track needs elevated permissions beyond `workspace-write` sandboxing (such as network installs or host-level GUI/browser tools), and whether the user requested **branch-only / PR landing** (default: safe fast-forward landing onto the target branch) or **in-place single-track execution** (default: isolated worktree).
2. Resolve the execution backend and confirm backend, model/profile, and elevated permissions using [agent-dispatch](../agent-dispatch/SKILL.md) in **`workspace-write`** mode:
   - Require isolated worktree support for parallel tracks and concurrent multi-session isolation (routing to the External CLI Backend whenever native subagents share the parent workspace).
   - Because both backends commit onto `exec/<task-id>/<role>` in the shared Git repository, individual parallel tracks may use different backends or models when helpful.

## 2. Prepare isolated workspaces

Keep all implementation, conflict resolution, integration, and verification inside task-isolated Git worktrees so concurrent sessions never race on the main checkout or `.git/index`.

1. Record `<repo>` (basename of the repository root; disambiguate with a short suffix only if another repo collides), `<task-id>`, `<target-branch>`, and `<base-commit>` SHA (after landing any required `Foundation` or approved contract stub).
2. Update the main repo's `.exec-plans/<task-id>/report.md` to `Status: IN_PROGRESS` before launching workers so concurrent planning sessions immediately see this task is active.
3. Prepare isolated workspace(s) following the `exec/<task-id>/<role>` contract in [SKILL.md](SKILL.md):
   - **External CLI Backend (coordinator-managed worktrees)**:
     - Create worktree(s) off `<base-commit>` at the contract path (`<role> = task` for single-track; `<role> = <track-id>` for parallel tracks). Run directly in the main checkout **only** when the user explicitly requests in-place single-track edits or heavy non-relocatable build caches make a worktree impractical (and no concurrent session is active there); when running in-place on a clean tree with confirmed per-slice commits, prefer switching to a dedicated local branch (`exec/<task-id>/task`) to preserve build caches while keeping `<target-branch>` clean.
     - Copy `.exec-plans/<task-id>/` into each created worktree at the same relative path `.exec-plans/<task-id>/`. Because `.exec-plans/` is git-ignored, this keeps `git status` clean while letting any sandboxed worker CLI read `plan.md` inside its own working root.
     - If repo-root `.worktreeinclude` exists and lists additional git-ignored files needed for builds or tests (such as local env files), copy those into each worktree as well (skipping `.exec-plans/`, already copied above).
   - **In-Harness Native Backend (harness-managed worktrees)**:
     - Do not run `git worktree add` manually—Step 3 provisions each worker's isolated worktree/share workspace at spawn time and instructs the worker to run `git checkout -b exec/<task-id>/<role> <base-commit>` as its first Git step.
     - Because git-ignored `.exec-plans/<task-id>/` may be absent inside a harness-managed worktree and sandboxes may isolate the parent checkout, prepare the self-contained plan (or assigned track contract, `Durable Decisions`, `Non-Goals`, and `Verification`) to pass inline in the Step 3 prompt instead of assuming `.exec-plans/` is readable there.

## 3. Dispatch asynchronously

1. Compose each worker prompt so the worker follows [execute.md](execute.md) and clearly receives:
   - The execution contract (`.exec-plans/<task-id>/plan.md` for coordinator-managed worktrees, or the inline self-contained contract for harness-managed worktrees), assigned `<track-id>` if parallel, and target branch `exec/<task-id>/<role>` off `<base-commit>`.
   - Instruction to commit each completed vertical slice or self-contained logical unit on `exec/<task-id>/<role>` as soon as its verification passes using repository commit conventions, run all applicable verification checks, and return a concise structured handoff: **branch name, head commit SHA, and commit list**, **changed files** (highlighting any edits outside `Primary Ownership` for parallel tracks), **material decisions or surprises**, and **exact verification commands and observed results**.
   - For coordinator-managed single-track worktrees, instruct the worker to maintain sibling `report.md`; for parallel tracks and harness-managed native workers, collect the structured reply and update the main repo's `report.md` from the coordinator.
2. Launch independent workers concurrently using [agent-dispatch](../agent-dispatch/SKILL.md) (Step 3) and wait reactively, retaining each worker handle or captured `session_id` and log path for revision turns and cleanup.

## 4. Review and bounded revision loop

As each worker finishes:

1. Inspect outcome/exit status, structured reply, and **actual Git state** (`git diff <base-commit>..exec/<task-id>/<role>` or `<base-commit>..<head-commit-sha>`, commit log, and for coordinator-managed worktrees `git -C <worktree> status --short`), following [review.md](review.md).
2. Handle failures or `BLOCKED` replies pragmatically:
   - If caused by a coordinator setup issue (for example a missing copied env/config file), fix the setup and re-run.
   - Otherwise update main repo `.exec-plans/<task-id>/report.md` to `Status: BLOCKED`, keep the affected worker/worktree intact, and escalate to the user with the failure evidence, branch/worktree location, and session/log details.
3. If review finds issues that need revision:
   - Write concrete findings to main repo `.exec-plans/<task-id>/review.md` (and copy the updated `review.md` into the worker's worktree for coordinator-managed worktrees).
   - Send a targeted revision prompt via [agent-dispatch](../agent-dispatch/SKILL.md) (Step 4 resume/follow-up, inlining the findings for harness-managed workers) instructing the worker to apply the fixes on the unlanded `exec/<task-id>/<role>` branch—folding review fixes into the owning logical unit where practical rather than leaving review-churn commits—and return the updated head commit SHA, commit list, and verification summary.
   - Cap autonomous revision loops at **2 rounds** per track/task. If unresolved issues remain after 2 rounds, update main repo `report.md` to `Status: BLOCKED` and escalate to the user instead of looping indefinitely.

## 5. Integrate, verify, safely land, and clean up

Never edit files, resolve merge conflicts, or run builds in the main checkout (outside an explicit single-track in-place exception).

1. **Complete verification inside an isolated worktree**:
   - **Single-track (worktree)**: confirm all verified changes are committed on `exec/<task-id>/task` with fresh passing `Verification (Definition of Done)` evidence. (If executed in-place directly on `<target-branch>`, verify `report.md` directly and skip the worktree landing/cleanup steps below; if executed in-place on a dedicated local branch `exec/<task-id>/task`, switch back to `<target-branch>` to land or preserve that branch cleanly without removing the main checkout.)
   - **Parallel tracks**: review completed tracks as they arrive while sibling tracks still run. Once all tracks pass review, run the `Integration` pass in a dedicated isolated integration workspace on branch `exec/<task-id>/integrate` off current `<target-branch>` `HEAD` (using either a harness-managed isolated integration worker or a coordinator-created integration worktree with `.exec-plans/<task-id>/` and any `.worktreeinclude` files copied in): integrate each accepted track's full commit range (`<base-commit>..exec/<task-id>/<track-id>` via `cherry-pick` or `merge`), reconcile overlapping or spillover edits per `Durable Decisions`, finish cross-track wiring, commit on `exec/<task-id>/integrate`, and run the full `Verification (Definition of Done)`.
2. **Verify history hygiene, rebase onto latest `<target-branch>`, and re-verify inside the worktree**:
   - Let `<final-branch>` be `exec/<task-id>/task` (single-track) or `exec/<task-id>/integrate` (parallel).
   - Inspect `git log <base-commit>..<final-branch>`: keep already-clean verified slice commits as-is; if review revisions or mid-task reversals still left trial-and-error commits on the unlanded branch, fold them into clean logical commit(s) and re-run the full `Verification (Definition of Done)` before landing.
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
   - **Landed onto `<target-branch>`**: release/kill any harness-managed task workers, remove any coordinator-managed task worktrees (`git worktree remove`), and remove temporary external CLI output/log files; delete `<final-branch>` with safe lowercase `git branch -d` (confirming it is merged); delete integrated track branches (`git branch -d`, or `-D` only if integrated via `cherry-pick` after verifying all track changes are in `<target-branch>`); run `git worktree prune`; `rmdir` any empty coordinator task directory `.../exec-plans/worktrees/<repo>/<task-id>`.
   - **Verified on branch (Case 3)**: release/kill all intermediate and final harness-managed workers, remove all coordinator-managed worktrees, and remove temporary external CLI output/log files (commits remain safely on `<final-branch>`); delete integrated track branches (same `-d` / cherry-pick check against `<final-branch>`); run `git worktree prune` and `rmdir` any empty task directory; **preserve `<final-branch>`**.
   - **Failed, `BLOCKED`, or escalated**: keep the affected worker(s), worktree(s), logs, and branch(es) intact so the user can inspect or take over.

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
