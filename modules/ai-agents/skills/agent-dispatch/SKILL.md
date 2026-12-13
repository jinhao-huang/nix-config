---
name: agent-dispatch
description: Delegate reviews, second opinions, investigations, or scoped code changes to external AI CLIs or worktree-isolated workers. Use when routing a design, plan, diff, or task to another agent CLI or model, or when loaded by an orchestration workflow such as `exec-plan` for backend selection, model confirmation, async execution, and session resume.
---

# Agent Dispatch

Unified, harness-agnostic transport protocol for delegating work to another AI agent—either an external agent CLI or a worktree-isolated in-harness worker—without polluting the coordinator's context or hardcoding tool or model assumptions.

Discover native capabilities from the coordinator's active tool schemas and external CLI flags from `<cli> --help`, using [runners.md](runners.md) only as a lookup cache.

## 1. Choose mode and backend

1. **Execution mode**:
   - **Read-only** (design or plan critique, code/diff review, second opinion, bug diagnosis, research): run directly against the target directory under a read-only sandbox—no Git worktree needed. For full code reviews, pair with the [code-review skill](../code-review/SKILL.md) (which defines the Standards and Spec review axes and diff pinning).
   - **Workspace-write** (code edits, fixes, implementation): default to an isolated Git worktree so concurrent sessions never race on the main checkout. Run in-place only for an explicit single-track task with no concurrent sessions and a clean or safely scoped working tree. Escalate beyond workspace-write (such as network installs or host/GUI tools) only with user approval.
2. **Backend transport** (map onto the six orchestration primitives in [runners.md](runners.md)):
   - **External CLI Backend** (any headless agent CLI invoked via shell): use for cross-model or cross-harness delegation, when CLI-level model/profile/reasoning controls are needed, or when the current harness lacks native worktree isolation for an isolated write task.
   - **In-Harness Native Backend** (executing within the current harness): inspect active tool schemas at runtime. For isolated write tasks, use a native agent-spawning tool **only** when it provides isolated worktree/branch workspaces; when native subagents share the parent workspace, route isolated or parallel write tasks to the External CLI Backend instead. Default to lightweight 1:1 subagents; use a heavier team/swarm mode only when the user explicitly requests it, is already in an active team/swarm session, or explicitly asks for a capability only that mode provides—never launch a heavy team/swarm mode unprompted.

## 2. Confirm backend, model, and permissions

- **Fast path**: if the user already specified both target backend/CLI and model/profile (including explicitly saying to use the default) and no elevated permissions are needed, proceed immediately without asking again.
- **Single-shot confirmation**: if the backend, model/profile, or elevated permissions remain unspecified, first inspect the target backend's available model options or local default config when readable so you can display the active default, then confirm in **one** concise prompt. When dispatching multiple tasks with noticeably uneven complexity, optionally note heavier vs routine items so the user can assign per-task models if desired. Never hardcode model names or dispatch with an unconfirmed model.

## 3. Dispatch asynchronously

1. **Compose a self-contained prompt** (the delegated agent has no access to this chat history):
   - **Read-only tasks**: include the pinned scope (exact files, design/plan text, or Git base ref / diff scope and relevant untracked files), the concrete question or review focus, and the requested output shape (concise actionable findings with file/line evidence, severity, and explicit uncertainty).
   - **Write tasks**: include the execution contract, target working directory or branch, required verification commands, and structured handoff fields (changed files, branch and commit SHA(s) if worktree-isolated, material decisions/surprises, and exact verification commands and observed results).
2. **Launch asynchronously and wait reactively**—never busy-poll or `sleep` in a loop:
   - **External CLI Backend**: invoke the headless CLI directly in the background with simple, prefix-matchable arguments; pass long prompts via stdin or a temp file to avoid shell-quoting issues; redirect full stdout/stderr to a temp log file and isolate the final reply (output-file flag or parsed event) plus any returned `session_id`; set a generous stall-check timeout notification when supported.
   - **In-Harness Native Backend**: spawn asynchronously with the confirmed isolation mode and model, retaining the worker handle for follow-up turns and cleanup.

## 4. Verify, synthesize, and optionally resume

1. **Cross-check before trusting**:
   - **Read-only tasks**: verify reported file paths, line numbers, and claims against actual repository files or Git state before adopting or presenting them; filter out false positives and present confirmed findings cleanly.
   - **Write tasks**: inspect actual Git state (`git diff`, `git status --short`, commit log) and verification output rather than relying on the reply alone.
2. **Follow-up turns and revisions**: keep the captured `session_id` (or live native worker handle) so follow-up questions or revision rounds reuse context via CLI session resume or native messaging. If resume is unsupported or fails, run a fresh non-interactive pass with prior context.
3. **Clean up**: remove temporary prompt, output, and log files created for external CLI runs once synthesized. On failure or escalation, preserve the affected worker, worktree, log, and `session_id` so the user can inspect or take over interactively.
