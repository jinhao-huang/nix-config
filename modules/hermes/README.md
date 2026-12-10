# Hermes

Hermes uses the official Home Manager module on Linux and macOS. Nix manages
the program, services, and default configuration; authentication state,
sessions, memory, scheduled jobs, and locally created skills remain writable.

## Per-host configuration

Set `hermes` in [hosts/linux.nix](../../hosts/linux.nix) or
[hosts/darwin.nix](../../hosts/darwin.nix) using official
[`services.hermes-agent` options](https://hermes-agent.nousresearch.com/docs/getting-started/nix-setup#home-manager-module).
Enable the CLI (`hermes.enable`), gateway (`hermes.gateway.enable`), and
Dashboard (`hermes.backend.mode = "dashboard"`) independently per host.

[Shared policy](../../profiles/home/hermes/default.nix) disables update checks,
automatic adoption of external Codex/Claude logins, and lazy installs.
Platform profiles own environment hints and Linux proxy wrapping (`modules.hermes.systemdProxy`).

### Local overrides

Place host-specific overrides in Git-ignored `hosts/inventory.local.nix`
(loaded automatically by `nix run .#deploy` when non-empty). Hermes attributes
merge recursively; scalars and lists replace tracked values:

```nix
{
  laptop.hermes = {
    enable = true;
    gateway.enable = false;
    settings.model = {
      provider = "custom";
      default = "private-model-id";
      base_url = "https://llm.example.internal/v1";
      api_mode = "chat_completions";
    };
    environmentFiles = [ "/Users/example/.config/nix-config/hermes.env" ];
  };
}
```

Keep keys and tokens in private runtime files (mode `0600` or `0400`, parent
`0700`), never in Nix values. For Telegram, provide `TELEGRAM_BOT_TOKEN` in an
env file and `TELEGRAM_ALLOWED_USERS` as comma-separated numeric user IDs.

## Secrets and activation

The macOS and Linux Dashboards share the Proton Pass references in
[constants.nix](constants.nix). On macOS, sign in to Proton Pass before
`switch`; activation resolves and validates the references before writing state.
On Linux, publish credentials with `nix run .#host-secrets -- <host>`
([Linux setup](../../docs/linux.md#host-secrets-and-hermes)) before switching and after rotation.

Activation:
1. Validates model settings, secret-file permissions, Telegram rules, and
   resolved Proton Pass values before `writeBoundary`.
2. Creates or repairs `~/.hermes` (and any named profiles) with mode `0700`.
3. Replaces `config.yaml` and atomically replaces `.env` (`0600`). Public values
   come first, followed by private files and Proton Pass values. Empty
   declarations clear `.env`.
4. Restarts active systemd units or loaded launchd agents when config or
   environment changes, retaining `.restart-needed` across failed restarts.

Run runtime regression checks (substitute native system on Linux):

```sh
nix build --no-link .#checks.aarch64-darwin.hermes-runtime
```

## Maintenance

Back up `~/.hermes` before upgrading; Home Manager rollback does not restore
application state. Both platforms use the cached package from `llm-agents`
wrapped by [package.nix](package.nix) with the Home Manager module from
`hermes-agent`.

When updating `llm-agents`, test the unpatched cached Hermes package:
`HERMES_PYTHON` must import `packaging` and `hermes_cli` with `PYTHONPATH`
unset, and a new Dashboard chat must reply with authentication enabled. Once
upstream satisfies both and exposes `hermesVenv`, remove the wrapper in
[package.nix](package.nix).

## Data paths and removal

Defaults: `~/.hermes` and `~/hermes-workspace`. Logs live in `journalctl --user`
on Linux and `~/Library/Logs/hermes-{agent,backend}*.log` on macOS.

Set `hermes.enable = false` and switch to remove managed services while
preserving runtime state. Remove `~/.hermes`, workspace files, secret files, and
logs manually if uninstalling permanently.
