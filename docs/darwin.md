# macOS setup

Run from the repository root as the regular user. Select the machine's role;
it is independent of the hardware model and macOS hostname:

```sh
deploy_host=laptop # Use desktop on the desktop Mac.
```

Set this variable again in each new shell.

## Before first activation

Nix, Git, and [Homebrew](https://brew.sh/) must already be installed. Check
`username`, `homeDirectory`, `authorizedKeyFiles`, and the application choices
in [hosts/darwin.nix](../hosts/darwin.nix) for the selected role. If Hermes is
enabled, check its [credential source](../modules/hermes/README.md#secrets-and-activation)
before activation.

If the build needs transparent proxying, place the official Surge Mac release at
`/Applications/Surge.app`, open it, and enable Enhanced Mode first. Homebrew
Bundle adopts this copy as the managed `surge` cask during activation.

Authenticate Proton Pass before its launch agent starts:

```sh
nix --extra-experimental-features "nix-command flakes" \
  run .#proton-pass-cli -- login
```

## First activation

Activate nix-darwin once after the preparation above. This command also works
before `darwin-rebuild` is available and passes the `cache.numtide.com` binary
cache options for the initial switch before `nix.settings` persists them:

```sh
nix --extra-experimental-features "nix-command flakes" \
  run .#deploy -- switch "$deploy_host"
```

Restart the terminal after activation to load the environment.

## GitHub CLI

Sign in once after activation; later shells reuse the saved login:

```sh
gh auth login --web --git-protocol ssh --skip-ssh-key
gh auth status
```

Git transport uses SSH (via the Proton Pass SSH agent) and `gh` is configured
with `git_protocol = "ssh"` and `gitCredentialHelper.enable = false`. Pass
`--git-protocol ssh --skip-ssh-key` so `gh` keeps the agent-managed SSH keys
untouched and does not run `gh auth setup-git`. If an older login left HTTPS in
`~/.config/gh/hosts.yml`, reset it with
`gh config set git_protocol ssh --host github.com`.

## Hermes

The [desktop role](../hosts/darwin.nix) enables Hermes and its Dashboard. Before
switching, store the MiniMax China subscription key in the Proton Pass field
referenced by `MINIMAX_CN_API_KEY` in [constants.nix](../modules/hermes/constants.nix).
New chats default to MiniMax; to switch a session to DeepSeek, enter
`/model deepseek-flash --provider deepseek --session`.

Follow [Hermes over HTTPS](../modules/tailscale/README.md#hermes-over-https) for
browser access. To chat in the terminal after activation, run `hermes --tui`.

If the gateway is enabled, check it with:

```sh
launchctl print "gui/$UID/org.nix-community.home.hermes-agent"
tail -n 50 ~/Library/Logs/hermes-agent.err.log
```

Surge handles egress. See [Hermes maintenance](../modules/hermes/README.md) for
upgrades and overrides. Do not run `hermes update`.

## Telegram MCP

Both Macs run a [pinned image](https://github.com/users/jinhao-huang/packages/container/package/telegram-mcp)
through a [Home Manager launch agent](../modules/telegram-mcp/default.nix).
Open OrbStack and set it to start at login. Switching over SSH works with Docker
stopped; the agent runs in the logged-in macOS session.

Both Macs store the session and downloads under `~/.local/share/telegram-mcp/`
by default. `switch` creates `telegram/` and `downloads/` with mode `0700` and
reports the path of any missing session or credentials file.

Check out `v3.3.20` and follow the [upstream login and migration guide](https://github.com/chigwell/telegram-mcp/blob/v3.3.20/README.md#quick-start)
on each Mac that lacks a session file (each Mac needs its own Telegram session).
Put API credentials in a temporary `.env` in that checkout. Generate a dedicated
session string and choose yes when prompted to save it, or put an existing string
in `.env` as `TELEGRAM_SESSION_STRING`. Leave the account label empty for the
following migration command; for a labeled string, pass the matching `--account`
to `migrate_session.py`.

```sh
uv sync --locked --no-dev --no-install-project --no-build
uv run --no-sync python session_string_generator.py
session_dir="${XDG_DATA_HOME:-$HOME/.local/share}/telegram-mcp/telegram"
install -d -m 0700 "$session_dir"
uv run --no-sync python migrate_session.py --target "$session_dir/telegram.session"
```

After migration, place `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, and
`TELEGRAM_ALLOWED_CHAT_IDS` (unquoted `KEY=value`, mode `0600`) in
`${XDG_CONFIG_HOME:-$HOME/.config}/nix-config/telegram-mcp.env`, then remove the
temporary `.env`.

Set MCP clients to `http://127.0.0.1:8765/mcp`. Verify the container and logs:

```sh
docker --context orbstack compose -f "${XDG_CONFIG_HOME:-$HOME/.config}/nix-config/telegram-mcp/compose.yaml" ps
```

Logs go to `~/Library/Logs/telegram-mcp.log`. After editing the env file, run
`launchctl kickstart -k "gui/$UID/org.nix-community.home.telegram-mcp"`.

## Music library

On the desktop Mac, clone [Metaweave](https://github.com/jinhao-huang/metaweave)
into `musicLibrary.checkout` from [hosts/darwin.nix](../hosts/darwin.nix). With
Hermes enabled, `switch` warns if `skills/metaweave/SKILL.md` is missing. Install
the locked runtime from the checkout (repeat after lockfile updates):

```sh
uv sync --locked --no-dev --no-build --managed-python
```

`switch` creates the `music-library` profile using the same Proton Pass model
credentials as `default`. After setting up [Telegram MCP](#telegram-mcp), verify
connectivity with `hermes -p music-library mcp test telegram-mcp`.

In the Dashboard, select `music-library` and open a new chat. Telegram MCP saves
attachments up to 200 MiB into its `downloads/` directory (the profile's working
directory). Download larger attachments separately, keep task records outside
the music root, and use the configured `nasHost` SSH alias for in-place NAS work.

## Remote access

- [Tailscale ingress](../modules/tailscale/README.md) covers enrollment,
  connection checks, and logs. Surge continues to handle egress.
- [macOS Remote Login](../profiles/system/darwin/remote-login/README.md) uses
  separate authorization from Tailscale SSH.
- Add `iscas-square.internal = <relay-ip>` under `[Host]` and
  `DOMAIN,iscas-square.internal,DIRECT` under `[Rule]` in the shared Surge
  profile so `ssh iscas-square` and `ssh iscas-r750xa` bypass Tailscale relays.
  Use `iscas-square-ts` and `iscas-r750xa-ts` as Tailscale fallbacks. Host keys
  for both logical aliases are pinned declaratively via `UserKnownHostsFile`.

## Coding agents

- **DeepSeek Harness**: open the Homebrew app and add an API key in
  **Settings -> Models**. [Harness policy](../modules/deepseek-harness/default.nix)
  disables telemetry, extra session-log uploads, and Desktop analytics.
- **MiniMax Code**: sign in once in a new shell with `mcode login --region cn`
  (or set `MCODE_PROVIDER_API_KEY`).
- **T3 Code**: installed by Homebrew; [the macOS home profile](../profiles/home/darwin.nix)
  disables telemetry and provider update checks while keeping user settings
  writable. On first launch, configure a local ACP provider running `mcode`
  with argument `acp` (after signing in to MiniMax Code) and enable the
  built-in **Pi** provider.

## Spotlight exclusions

`switch` synchronizes macOS Spotlight Search Privacy exclusions declared in
[the macOS home profile](../profiles/home/darwin.nix) via
[modules/spotlight](../modules/spotlight/default.nix). Missing directories are
skipped until created, entries removed from Nix are removed automatically, and
undeclared third-party or manual exclusions are preserved and reported. Go
module storage stays outside `~/go` via XDG `GOPATH` (`~/.local/share/go`) in
[common.nix](../profiles/home/common.nix). On existing machines with a legacy
`~/go` directory, clear its read-only module cache after switching with
`GOPATH=~/go go clean -modcache` and remove `~/go` once confirmed empty of
custom files.

If a future macOS release restricts `Metadata.framework` and `switch` prints a
fallback warning, open Search Privacy manually and add the declared paths
(press `Cmd+Shift+G` in the picker for hidden or `~/Library` paths):

```sh
open x-apple.systempreferences:com.apple.Spotlight-Settings.extension
```

Do not disable Spotlight globally (`mdutil -i off /`). Raycast file search and
[mas-metadata-guard](../profiles/system/darwin/mas-apps/guard.nix) require
Spotlight indexing on `/Applications` and personal directories.

## Maintenance and recovery

For routine rebuilds and input updates, see [README.md](../README.md).

If activation preceded Proton Pass authentication, stop the agent before
logging in, then reactivate:

```sh
launchctl bootout "gui/$UID/org.nix-community.home.proton-pass-ssh-agent" 2>/dev/null || true
pass-cli login
nix run .#deploy -- switch "$deploy_host"
```

Stop the agent before logging out so loaded SSH keys leave memory:

```sh
launchctl bootout "gui/$UID/org.nix-community.home.proton-pass-ssh-agent" 2>/dev/null || true
pass-cli logout
```
