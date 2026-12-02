# Dispatch Branch

Orchestrate execution of an approved `.exec-plans/<YYYYMMDD>-<slug>/plan.md` by dispatching non-interactive external worker CLI session(s), reviewing actual Git output, running bounded revision passes when needed, and integrating the result.

Keep this protocol harness-agnostic: never assume a specific coordinator or worker CLI. Map concrete flags through [runners.md](runners.md) or `<cli> --help`.

## 1. Resolve worker CLI and runtime policy

1. Identify the target worker CLI from the user's request (or prior confirmation in the current conversation). If unspecified, ask the user once which worker CLI to use.
2. Read [runners.md](runners.md) to map the CLI to the five orchestration primitives:
   - **Non-interactive execution** (prompt via argument or stdin)
   - **Working directory binding** (target checkout or coordinator-created worktree)
   - **Non-interactive permission / sandbox policy** (workspace-write without interactive approval stalls)
   - **Structured output capture** (final reply + log file + optional `session_id`)
   - **Session resume** (optional: continue the same worker context on revision passes)
   For any CLI not listed in [runners.md](runners.md)—or when installed flags differ—inspect `<cli> --help` directly to map these primitives.
3. Read `.exec-plans/<YYYYMMDD>-<slug>/plan.md` to determine whether the plan is **single-track** or **parallel tracks**, and whether a `Foundation` stage or base-branch contract stub must land before worktrees branch off.
4. Confirm with the user before dispatching if any track requires elevated worker permissions beyond standard workspace-write sandboxing (such as network installs or host-level browser/GUI tools).

## 2. Prepare workspaces

- **Single-track**:
  - Run in the target checkout by default.
  - If the checkout has unrelated uncommitted work you want to isolate, create a single temporary `git worktree` off `HEAD` instead.
- **Parallel tracks**:
  - Record the base branch and base commit SHA (after landing any required `Foundation` or approved contract stub).
  - Create one temporary `git worktree` per track on a dedicated temporary branch, placed outside the repository working tree (for example under `/tmp/exec-plan-<slug>-<track-id>` or a sibling worktrees directory) so untracked paths never interfere with repo builds.
  - Copy `.exec-plans/<YYYYMMDD>-<slug>/` into each worktree at the same relative path `.exec-plans/<YYYYMMDD>-<slug>/`. Because `.exec-plans/` is git-ignored, this keeps `git status` clean while letting any sandboxed worker CLI read `plan.md` inside its own working root.
  - If repo-root `.worktreeinclude` lists additional git-ignored files needed for builds or tests (such as local env files), copy those into each worktree as well (skipping `.exec-plans/`, already copied above).

## 3. Dispatch asynchronously

- Compose each worker prompt using the corresponding Simplified Chinese handoff prompt from [plan.md](plan.md#3-handoff-to-the-user) (referencing `.exec-plans/<YYYYMMDD>-<slug>/plan.md` and, for parallel tracks, the assigned `<track-id>`).
- Launch independent tracks concurrently in the background using the coordinator's async command runner.
  - Capture each worker's full stdout/stderr to a log file, and capture its final message (via output-file flag if supported, or parsed from the log) plus any returned `session_id` so raw event streams do not flood coordinator context.
  - Invoke the worker CLI directly with simple, prefix-matchable arguments rather than wrapping it in complex shell pipelines.
  - Set a generous stall-check timeout notification when supported, then end the turn and wait reactively—never busy-poll or `sleep` in a loop.

## 4. Review and bounded revision loop

As each worker finishes:

1. Inspect exit status, final reply, and **actual Git state** in the worker's directory (`git status --short`, commit SHA, `git diff <base>..HEAD`), following [review.md](review.md).
2. Handle non-zero exits or `BLOCKED` replies pragmatically:
   - If caused by a coordinator setup issue (for example a missing copied env/config file), fix the setup and re-run.
   - Otherwise stop and escalate to the user with the failure evidence, worktree path, and log/session details.
3. If review finds issues that need revision:
   - Write concrete findings to `.exec-plans/<YYYYMMDD>-<slug>/review.md` (and copy the updated `review.md` into the track's worktree for parallel tracks).
   - Send a targeted revision prompt referencing `review.md`:
     - Prefer the worker CLI's **session resume** primitive with the captured `session_id` to preserve worker context.
     - If the CLI does not support resume (or resume fails), run a fresh non-interactive pass in the same worktree/checkout with `plan.md` and `review.md`.
   - Cap autonomous revision loops at **2 rounds** per track/task. If unresolved issues remain after 2 rounds, stop and escalate to the user instead of looping indefinitely.

## 5. Integrate, verify, and clean up

- **Single-track**:
  - Once review accepts the result, verify `report.md` records fresh `Verification (Definition of Done)` output and `Status: DONE`.
  - If executed in a temporary worktree, integrate the verified commit(s) onto the target branch and remove the temporary worktree and branch.
- **Parallel tracks**:
  - Wait until all parallel tracks pass review (you may review completed tracks as they arrive while sibling tracks are still running).
  - Run the `Integration` pass in the target branch checkout (either directly as the coordinator or by dispatching a final integration worker): integrate all accepted track commits (`cherry-pick` or `merge`), reconcile overlapping or spillover edits in line with `Durable Decisions`, finish cross-track wiring, run the full `Verification (Definition of Done)`, and update `.exec-plans/<YYYYMMDD>-<slug>/report.md` to `Status: DONE`.
  - Only after integration and full verification pass, remove temporary worktrees (`git worktree remove`) and delete temporary track branches (`git branch -d`). If escalating a failure or blocker, keep the affected worktree intact so the user can inspect or take over.

## 6. Report to the user

Deliver a concise final report containing:

1. Overall status (`DONE`, `BLOCKED`, or escalated) and delivered behavior against `Purpose & Big Picture`.
2. Final commit(s) / changed files and any accepted deviations from `Decision Log` or track handoffs.
3. Fresh verification commands run and observed results.
4. For any paused, blocked, or escalated worker: its worktree path (if preserved) and interactive takeover command (if the worker CLI supports resuming by `session_id`).
5. When `DONE`, note that `.exec-plans/<YYYYMMDD>-<slug>/` can be deleted once changes are committed.
