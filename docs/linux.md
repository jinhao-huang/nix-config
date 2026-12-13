# Linux setup and services

Run from this checkout as the managed Linux account without sudo. Home Manager
manages the user environment; the host OS and Nix daemon remain
administrator-owned. Configure hosts in [hosts/linux.nix](../hosts/linux.nix);
module options are declared directly under [modules/](../modules).

## Before first activation

Nix or Lix and Git must already be available. Using the `cache.numtide.com`
binary cache for `llm-agents` packages requires the account to be in the host
Nix daemon's `trusted-users` (otherwise Nix falls back to building those
packages from source). Check `username`, `homeDirectory`, and
`authorizedKeyFiles` in [hosts/linux.nix](../hosts/linux.nix). Keep an
existing SSH session open until a new connection succeeds after activation.

Prepare enabled features before switching:

- **sing-box**: if `singBox.enable` is set, prepare the [input files below](#sing-box-inputs).
- **Hermes**: if `hermes.enable` is set, [publish host credentials](#host-secrets-and-hermes) before switching.
- **Reverse SSH tunnel**: if `sshReverseTunnel.tunnels` is set, [publish tunnel credentials](#reverse-ssh-tunnel) before switching (or start the unit afterward).
- **GHCR**: if `dockerGhcr.enable` is set, [publish the GHCR token](#private-container-images) via `host-secrets --only ghcr`. The host provides Docker and Compose.
- **Tailscale**: if `tailnetHost` is set, check the MagicDNS hostname in the
  inventory and enroll after activation.

Hosts with systemd user services require a working systemd user manager and
user linger. Activation attempts to enable linger; ask the administrator to
enable it if permission is denied.

### sing-box inputs

Create `~/.config/sing-box/subscription.curl` outside Git with directory mode
`0700` and file mode `0600`, requesting native sing-box JSON over HTTPS:

```text
url = "https://subscription.example/private-token?format=json"
```

Alternatively, set `singBox.nodesFile` to a private JSON file (mode `0600`)
containing `{"outbounds": [...]}` and `singBox.subscription.requestFile = null`.
Both sources can be combined; share links are unsupported. See
[modules/sing-box/default.nix](../modules/sing-box/default.nix) for routing and
port options.

## First activation

Replace `example-host` with the target inventory key:

```sh
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
deploy_host=example-host
nix --extra-experimental-features "nix-command flakes" \
  run .#deploy -- switch "$deploy_host" -b before-hm
```

`-b before-hm` backs up conflicting files. Add `-n` for a dry run. On hosts
with a running `systemd --user` manager, `deploy switch` builds in the
foreground and activates in a detached transient unit
(`nix-config-deploy-switch.service`) so restarting `tailscaled` or a reverse
tunnel cannot abort activation mid-flight; inspect
`$XDG_RUNTIME_DIR/nix-config-deploy/last-switch.log` if your SSH session drops.
Open a new shell after activation to load managed commands and environment
variables. For routine changes, use the [build and switch flow](../README.md#build-and-switch).

## Shell and SSH

Home Manager does not change the login shell; start `zsh` or `tmux` explicitly.
For Git signing, connect with `ssh -A <ssh-host>` to forward the signing agent.
Put local SSH overrides in `~/.ssh/config.local`.

The Linux profile defaults `XDG_RUNTIME_DIR` to `/run/user/<UID>` when unset and
loads Home Manager session variables in both interactive and non-interactive
Bash/Zsh SSH sessions so `systemctl --user`, `tailscale-user`, and `with-proxy`
work directly.

Activation combines `authorizedKeyFiles` and any module-contributed restricted
entries (such as reverse-tunnel relay keys) into a user-owned regular
`~/.ssh/authorized_keys` (`0600` inside `0700` `~/.ssh`), avoiding Nix store
symlinks that fail OpenSSH `StrictModes`. The system SSH daemon must read that
path and listen on `127.0.0.1:22`.

## Reverse SSH tunnel

See [reverse SSH tunnel](../modules/ssh-reverse-tunnel/README.md) for the
architecture, security boundary, and key rotation steps.

1. Switch the relay host first so its `0700` state directory and restricted
   `authorized_keys` command are active.
2. Publish the target host's credentials from a Mac signed in to Proton Pass
   (pass `--ssh-host <backup-alias>` during initial bootstrap before the tunnel
   is online):

   ```sh
   nix run .#host-secrets -- iscas-r750xa --ssh-host iscas-r750xa-ts
   ```
3. Switch the target host (or start `ssh-reverse-tunnel-iscas-r750xa.service` if
   the credentials were published after activation) and verify it is active:

   ```sh
   systemctl --user status ssh-reverse-tunnel-iscas-r750xa
   ```

## Tailscale

Enroll the userspace daemon once after first activation:

```sh
tailscale-user debug localapi POST login-interactive
tailscale-user status --json
```

Open `AuthURL` to approve the device; `tailscale-user ip -4` prints its address.
The daemon forwards tailnet TCP 22 to system OpenSSH on loopback. On shared
servers, use a dedicated tag and restrict peer access in the
[tailnet policy](https://tailscale.com/docs/reference/syntax/grants).
Logs: `journalctl --user -u tailscaled`.

## sing-box

Run `with-proxy git fetch` for one command or `with-proxy bash` for a shell. The
wrapper requires an active `sing-box.service` and injects proxy credentials and
`no_proxy` into the child environment.

Failed input validation preserves the running proxy. If startup recovery fails,
restore the previous Home Manager generation and saved private configuration.
Logs: `journalctl --user -u sing-box`; diagnostics:
`~/.local/state/sing-box/snapshots/`.

## Private container images

If GHCR integration is enabled, publish the `read:packages`-only classic PAT
from Proton Pass via `nix run .#host-secrets -- <host> --only ghcr` (see
[GHCR authentication](../modules/docker-ghcr/README.md)) before pulling private
images. Do not run `gh auth login --web` on shared Linux hosts.

## Host secrets and Hermes

From a Mac signed in to Proton Pass, publish a Linux host's credentials before
its first switch and after each rotation:

```sh
nix run .#host-secrets -- example-host
```

Use `--ssh-host <alias>` (for example `iscas-r750xa-ts`) if the primary SSH
alias is not yet reachable, or `--only hermes` / `--only tunnel` / `--only ghcr`
to update one group. If adding a temporary direct `Host iscas-r750xa` override in
`~/.ssh/config.local`, include `ProxyCommand none` so OpenSSH does not inherit
the managed jump command. The publisher atomically writes `0600` files over SSH
and Linux reads them on `switch`.

With MagicDNS and HTTPS certificates enabled, confirm the Serve mapping before
granting your identity access to TCP `9119` (restrict direct access to the
backend port `19119`). Open `https://<node>.ts.net:9119/chat` and sign in.

```sh
systemctl --user status hermes-backend tailscale-serve-hermes
tailscale-user serve status
```

See [Hermes maintenance](../modules/hermes/README.md#maintenance) for upgrades
and state ownership.

## DeepSeek Harness

When `deepseekHarness.service.enable` is set in [hosts/linux.nix](../hosts/linux.nix),
enable MagicDNS and tailnet HTTPS certificates. Once `tailscale-user serve status`
shows the mapping, allow intended peers to reach TCP `3080` in the tailnet
policy (restrict direct access to the backend and cookie proxy ports). Read the
complete launch URL (including its private token) from the journal:

```sh
journalctl --user -u deepseek-harness -b --no-pager
```

Check ingress with `tailscale-user serve status` and:

```sh
systemctl --user status deepseek-harness deepseek-harness-proxy tailscale-serve-deepseek-harness
```

## Langfuse

When `langfuse.enable` is set in [hosts/linux.nix](../hosts/linux.nix), Home
Manager publishes the loopback Docker Compose service over Tailscale Serve
HTTPS once its `/api/public/health` endpoint reports `OK`. Allow intended peers
to reach the configured `httpsPort` (default `3000`) in the tailnet policy and
restrict direct access to `backendPort` (default `13000`).

```sh
systemctl --user status tailscale-serve-langfuse
tailscale-user serve status
```

## MiniMax Code

Sign in once after activation before using `mcode` (prefix with `with-proxy`
when outbound proxy routing is required), or set `MCODE_PROVIDER_API_KEY`:

```sh
mcode login --region cn --no-browser
```
