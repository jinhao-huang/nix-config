# Worker CLI Runners Reference

Convenience lookup table mapping external worker CLIs to the six orchestration primitives used by [dispatch.md](dispatch.md). Treat this file as a cache, not an allowlist: for any unlisted CLI—or if an installed version changes flags—inspect `<cli> --help` directly.

## Six orchestration primitives

Map any worker CLI onto these six primitives before dispatching:

1. **Non-interactive run**: execute a prompt to completion without a TUI.
2. **Working directory**: bind execution to a target checkout or coordinator-created `git worktree`.
3. **Permission / sandbox policy**: run non-interactively with workspace write access (avoid hanging on interactive approval prompts). Escalate beyond workspace-write only with user approval.
4. **Structured capture**: isolate the final reply (output file or parsed JSON event) and capture a `session_id` / `thread_id` if exposed, keeping full logs out of coordinator context.
5. **Session resume (optional)**: continue the same session non-interactively for review revisions, plus an interactive resume command for human takeover when needed.
6. **Model / profile selection (optional)**: inspect the CLI's local default model/profile configuration (when readable) to show the user before dispatch, and pass model/profile/reasoning overrides without hardcoding model names in the skill.

## Known CLIs

### Codex CLI (`codex`)

- **Non-interactive run + working dir + capture**:
  ```text
  codex exec -C <dir> -s workspace-write --approve-for-me --json -o <reply_file> "<prompt>"
  ```
- **Session ID**: `thread_id` in the `thread.started` JSONL event emitted on stdout. Do not pass `--ephemeral` when resume or takeover may be needed.
- **Automated revision resume**:
  ```text
  codex exec resume <thread_id> "<revision_prompt>"
  ```
  (Check `codex exec resume --help` if passing additional flags such as `-o` or `--json`.)
- **Interactive human takeover**:
  ```text
  codex resume <thread_id>
  ```
- **Model / profile selection**:
  - Inspect `~/.codex/config.toml` (`model`, `model_reasoning_effort`, `[profiles.*]`) to display the active default before dispatch.
  - Override per worker with `-m <model>`, `-p <profile>`, or `-c model_reasoning_effort=<level>`.
- **Notes**:
  - Respects `~/.codex/config.toml` and repo `AGENTS.md` automatically.
  - Because `codex exec` needs network access and `~/.codex` credentials, run it outside outer command sandboxes that block network or home config access; Codex retains its own `-s workspace-write` sandbox inside.
  - Prefer coordinator-created `git worktree add` + `-C <dir>` over `codex exec --worktree` so branches/paths stay deterministic and `codex exec resume` remains available.

## Adding or discovering another CLI

For any other CLI (for example `claude`, `pi`, `gemini`, `opencode`, etc.):

1. Run `<cli> --help` (and any headless subcommand help) to confirm exact flags on the installed version.
2. Map the six primitives above (including any `--model` / `--profile` flag and local default config location). If the CLI lacks session resume, fall back to a fresh non-interactive revision pass in the same worktree with `plan.md` + `review.md`.
3. Add a verified section here once used routinely.
