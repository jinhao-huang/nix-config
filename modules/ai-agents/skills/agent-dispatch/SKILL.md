---
name: agent-dispatch
description: Delegate reviews, second opinions, investigations, or worktree-isolated edits to external AI CLIs (e.g. Codex) or non-default models. Use for cross-CLI/cross-model tasks or when loaded by `exec-plan` for external-CLI dispatch and model confirmation.
---

# Agent Dispatch

Harness-agnostic protocol for delegating work to external AI CLIs or non-default/isolated workers without hardcoding model assumptions. Inspect active tool schemas or `<cli> --help` when an unlisted harness or CLI version differs from the notes below.

## 1. Mode, isolation, and confirmation

- **Read-only** (review, critique, diagnosis, research): run directly in the target directory under a read-only sandbox—no Git worktree needed.
- **Workspace-write** (code edits, implementation): isolate concurrent or delegated writes in a Git worktree; run in-place only for single-track work with no concurrent sessions and a clean or safely scoped tree. Route isolated or parallel writes to an external CLI whenever native subagents share the parent workspace.
- **Confirmation gate**:
  - **Fast path**: proceed immediately when no elevated permissions are needed and either (a) using the current harness's native subagents on the inherited/default model for routine read-only tasks or already-approved plans, or (b) the user already specified both target backend/CLI and model/profile (including "default").
  - **Single-shot confirmation**: required before invoking an external CLI without an explicit model/profile, switching a native subagent to a non-default or heterogeneous model, or escalating beyond `workspace-write` (such as network installs or host/GUI tools). Inspect available model options or local config first to show the active default, then confirm in one concise prompt. Never hardcode model names or dispatch an external CLI or non-default model unconfirmed.

## 2. Dispatch, verify, and clean up

- Send a self-contained prompt: pinned scope/refs and concrete question (read-only), or execution contract, target branch/directory, required checks, and structured handoff fields (write). Launch asynchronously and wait reactively—never busy-poll.
- **Cross-check before trusting**: verify reported paths, line numbers, and claims against actual repository files or Git state (`git diff`, `git status --short`, commit log) before adopting findings or landing changes.
- Retain the captured `session_id` or live native worker handle so follow-up turns and revisions reuse context (fall back to a fresh pass with prior context if resume fails).
- Remove temporary prompt, output, and log files (and coordinator worktrees) once synthesized or landed; on failure or escalation, keep workers, worktrees, logs, and `session_id` intact for inspection or interactive takeover.

## 3. External CLI worktree plumbing

- Create isolated worktrees at `${XDG_STATE_HOME:-~/.local/state}/exec-plans/worktrees/<repo>/<task-id>/<role>` (use sibling `../<repo>.worktrees/<task-id>/<role>` only when cross-filesystem or sibling layout requires it) via `git worktree add -b <branch> <path> <base-commit>`.
- Copy only needed git-ignored read-only inputs into the worktree: `.exec-plans/<task-id>/plan.md` (never `report.md`) and any repo-root `.worktreeinclude` files (such as `.env` or local fixtures).
- Launch headless CLIs in the background with simple prefix-matchable arguments; pass long prompts via stdin (`-`) or a temp file, redirect stdout/stderr to a temp log file, isolate the final reply (`-o <reply_file>`) plus `session_id`, and set a stall-check timeout notification when supported.
- Clean up after landing or preserving the branch with `git worktree remove <path>`, `git worktree prune`, and `rmdir` on empty task directories.

## 4. Runner gotchas and CLI reference

### Antigravity

- **Read-only (`TypeName: "research"`)**: runs in a read-only sandbox with file and read-only shell tools (`git diff`, `git log`, `git status`) but no write tools—use it for parallel exploration and Git/code review (`Workspace: "inherit"`, `Model: "inherit"`).
- **Isolated writes (`TypeName: "self"`)**: launch with `Workspace: "share"` (shares parent Git refs; if falling back to standalone `"branch"`, run `git fetch <worktree-path> +<branch>:<branch>` before diffing or landing, including after revisions or rebases) and `Model: "inherit"` by default (confirm explicitly for `pro` / `flash` / `flash_lite`). Inline contracts because git-ignored files like `.exec-plans/` are absent in `share` workspaces. Follow up via `send_message`, and **land or preserve refs before `manage_subagents(kill)`** (killing deletes the workspace).
- Use lightweight `invoke_subagent` by default; reserve `swarm` for explicit user requests or active swarm sessions. Do not use the `ConversationService` HTTP API for dispatch.

### Codex

- `spawn_agent` shares the parent workspace: well-suited for read-only exploration, reviews, and sequential single-track in-place runs with no concurrent sessions; route isolated or parallel writes to `codex exec -C <worktree>`.
- Read-only: `codex exec -C <dir> -s read-only --json -o <reply_file> -`
- Workspace-write: `codex exec -C <dir> -s workspace-write --approve-for-me --json -o <reply_file> -`
- Capture `thread_id` from the `thread.started` JSONL event (omit `--ephemeral`); resume via `codex exec resume --json -o <reply_file> <thread_id> -`, or hand off interactive takeover via `codex resume <thread_id>`.
- Inspect `~/.codex/config.toml` (`model`, `model_reasoning_effort`, `[profiles.*]`) before confirming; override with `-m <model>`, `-p <profile>`, or `-c model_reasoning_effort=<level>`.
- Run outside outer command sandboxes that block network or `~/.codex` (Codex keeps its own `-s` sandbox). Prefer coordinator `git worktree add` + `-C <dir>` over `codex exec --worktree` so paths/branches stay deterministic and `resume` works.

### Other harnesses and CLIs

- Claude Code supports `Agent` with `isolation: "worktree"` and agent-ID resume. For any other harness or CLI, inspect active tool schemas or `<cli> --help` directly.
