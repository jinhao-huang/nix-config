# Worker Backends & CLI Runners Reference

Convenience lookup cache mapping in-harness native backends and external agent CLIs to the six orchestration primitives used by [agent-dispatch](SKILL.md) and orchestrators such as [exec-plan](../exec-plan/dispatch.md). Treat this file as a cache, not an allowlist: for any unlisted harness or CLI—or when an installed version changes tools or flags—inspect active tool schemas or `<cli> --help` directly.

## Six orchestration primitives

Map any backend (native or external CLI) onto these six primitives before dispatching:

1. **Async isolated launch**: start an agent without a TUI blocking the coordinator (native spawn tool or headless CLI command).
2. **Working directory / worktree isolation**: target repository root for `read-only` or explicit in-place tasks, or a harness-managed / coordinator-created Git worktree for isolated `workspace-write` tasks.
3. **Permission / sandbox policy**: `read-only` for review, critique, research, and second opinions; `workspace-write` without hanging on interactive approval prompts for code edits. Escalate beyond workspace-write only with user approval.
4. **Structured handoff capture**: direct return message + worker handle (native) or isolated final reply + log file + `session_id` (CLI), keeping noisy transcripts out of coordinator context.
5. **Session resume / multi-turn follow-up (optional)**: native worker messaging/resume or CLI resume flag; fall back to a fresh pass with prior context if unavailable.
6. **Model / profile selection (optional)**: inspect native model options or local CLI config when readable to display the active default before dispatch, and pass model/profile/reasoning overrides without hardcoding model names in core protocol docs.

## Known harness-native backends

Use a harness-native backend for isolated write execution **only** when its active agent-spawning tool provides isolated worktree/branch workspaces. When native subagents share the parent workspace without worktree isolation, route isolated and parallel write tasks to the External CLI Backend instead.

### Codex (`spawn_agent`)

- **Worktree isolation**: **Not supported**—`spawn_agent` shares the parent workspace.
- **Routing rule**: Do not use `spawn_agent` for parallel write tracks or concurrent multi-session isolation; use the External CLI entry (`codex exec -C <worktree>`) below instead. Reserve `spawn_agent` for read-only tasks or explicit single-track in-place runs with no concurrent sessions.

### Antigravity

- **Default lightweight (`invoke_subagent`)**:
  - Launch with `TypeName: "self"`, `Workspace: "share"` for isolated write tasks (or `"inherit"` for read-only tasks), and confirmed `Model` tier (`inherit` / `pro` / `flash` / `flash_lite`).
  - Follow up or revise via `send_message(Recipient=<conversationId>, Message=...)`.
  - Clean up isolated workers **after** landing via `manage_subagents(Action: "kill", ConversationIds=[...])` (deletes the `share` worktree).
- **Explicit opt-in heavy (`swarm`)**:
  - Supports `workspace: "share"`, `swarm(action: "models")` exact model + live quota discovery, mid-flight model switching (`swarm(action: "model")`), `fork: "coordinator"`, and a shared message board.
  - Never start or inspect `swarm` unprompted (preview & quota-heavy); use only when the user explicitly requests `/swarm` / swarm mode, is already in an active swarm, or explicitly requests capabilities only `swarm` provides. Always land commits before `swarm(action: "kill")`.
- **Avoid**: Do not use the `ConversationService` HTTP API for agent dispatch (no reactive completion wakeup, no revision messaging, no worktree isolation).

### Claude Code (`Agent`)

- **Launch + isolation**: `Agent` tool with `isolation: "worktree"` for isolated write tasks (default workspace for read-only) and optional confirmed `model`.
- **Follow-up / revision**: resume the returned agent ID to preserve context across turns.

### Other or future harnesses

For any other harness (such as Pi, DeepSeek Harness, OpenCode, or future agents):

1. Inspect the active tool schemas at runtime for a native agent-spawning tool and check whether it supports isolated worktree/branch workspaces.
2. Map it onto the six primitives above; route isolated or parallel write tasks to the External CLI Backend whenever native worktree isolation is absent.

## Known external agent CLIs

### Codex CLI (`codex`)

- **Read-only run (review, design/plan critique, second opinion, investigation)**:
  ```text
  codex exec -C <dir> -s read-only --json -o <reply_file> "<prompt>"
  ```
  - Pass `-` as the prompt to read long prompts from stdin.
  - For quick Git diff reviews without custom context, `codex exec review --uncommitted|--base <branch>|--commit <sha> --json -o <reply_file> [prompt]` also exists when run from the repo root (it has no `-C` flag, so prefer `codex exec -C <dir> -s read-only` for uniform working-dir, sandbox, and profile control).
- **Workspace-write run (scoped edits / implementation)**:
  ```text
  codex exec -C <dir> -s workspace-write --approve-for-me --json -o <reply_file> "<prompt>"
  ```
- **Session ID**: `thread_id` in the `thread.started` JSONL event emitted on stdout. Omit `--ephemeral` whenever follow-up or takeover may be needed.
- **Automated follow-up / revision resume**:
  ```text
  codex exec resume --json -o <reply_file> <thread_id> "<follow_up_prompt>"
  ```
- **Interactive human takeover**:
  ```text
  codex resume <thread_id>
  ```
- **Model / profile selection**:
  - Inspect `~/.codex/config.toml` (`model`, `model_reasoning_effort`, `[profiles.*]`) to display the active default before dispatch.
  - Override per run with `-m <model>`, `-p <profile>`, or `-c model_reasoning_effort=<level>`.
- **Notes**:
  - Respects `~/.codex/config.toml` and repo `AGENTS.md` automatically.
  - Because `codex exec` needs network access and `~/.codex` credentials, run it outside outer command sandboxes that block network or home config access; Codex retains its own `-s read-only` / `-s workspace-write` sandbox inside.
  - For isolated write worktrees, prefer coordinator-created `git worktree add` + `-C <dir>` over `codex exec --worktree` so branches/paths stay deterministic and `codex exec resume` remains available.

## Discovering another CLI

For any other external CLI (for example `claude`, `agy`, `pi`, `gemini`, `opencode`, `dsh`, etc.):

1. Run `<cli> --help` (and any headless subcommand help) to confirm exact flags on the installed version.
2. Map the six primitives above for both `read-only` and `workspace-write` modes (including model/profile flags and local default config location). If the CLI lacks session resume, fall back to a fresh non-interactive pass with prior context.
3. Add a verified section here once used routinely.
