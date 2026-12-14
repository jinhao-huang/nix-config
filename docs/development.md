# Development

## Architecture and ownership

The flake composes host data, profiles, and feature modules into Darwin systems
and standalone Linux home environments.

| Location | Responsibility |
| --- | --- |
| [flake.nix](../flake.nix) | Inputs, package-source selection, shared home wiring, system/home composition, exported CLIs, and checks. |
| [hosts](../hosts) | Pure host inventory (`darwin.nix`, `linux.nix`), personal SSH inventory (`ssh.nix`), public user/host keys (`public-keys/`, `host-keys/`), shared reverse-tunnel topology and optional `host-local` override merging (`default.nix`). |
| [profiles/home](../profiles/home) | Shared CLI environment (`common.nix`), shared Hermes policy (`hermes/`), and platform user profiles (`darwin.nix`, `linux.nix`). |
| [profiles/system/darwin](../profiles/system/darwin) | Shared macOS settings, preferences, Homebrew/MAS apps, and Remote Login. |
| [modules](../modules) | Independently reusable features, typed options, runtime helpers, and tests. |
| [packages](../packages) | Exported standalone CLI derivations (`deploy`, `host-secrets`). |

Darwin integrates Home Manager and owns the system Lix installation. Linux
selects activation and shell tools; its OS and Nix daemon remain
administrator-owned.

## Host inventory and local overrides

Each top-level attribute in [hosts/darwin.nix](../hosts/darwin.nix) defines a
`darwinConfigurations` entry; each entry in [hosts/linux.nix](../hosts/linux.nix)
defines a `homeConfigurations` entry. Register shared public keys in
[hosts/public-keys/default.nix](../hosts/public-keys/default.nix) and SSH host
aliases in [hosts/ssh.nix](../hosts/ssh.nix).

| Field | Platform | Purpose |
| --- | --- | --- |
| `system`, `username`, `homeDirectory` | Both | Target platform and primary account details. |
| `authorizedKeyFiles` | Both (optional on Linux) | Public key paths for nix-darwin OpenSSH (macOS) or `~/.ssh/authorized_keys` (Linux; omit or set `null` to leave unmanaged). |
| `tailnetHost` | Both (optional) | MagicDNS hostname used by Tailscale Serve endpoints; enables userspace Tailscale on Linux. |
| `pi` | Both | Optional Pi startup defaults (`model`, `thinkingLevel`); schema in [startup-defaults-type.nix](../modules/pi/startup-defaults-type.nix). |
| `hermes` | Both | Attribute set passed to `services.hermes-agent`. |
| `homebrew.casks` | Darwin | Host-specific Homebrew casks appended to the shared list; use `[]` for none. |
| `musicLibrary` | Darwin (optional) | Metaweave `checkout` path and `nasHost` SSH alias for the `music-library` Hermes profile. |
| `flawsDir` | Both (optional) | Exports `$FLAWS_DIR` (including Linux `systemd --user`), adds the AI agent archive pointer, registers Zsh `~flaws`, configures per-repo Git hooks/rebase, and keeps `0700` on Linux. |
| `goToolchainDir` | Both (optional) | Exports `$GO_TOOLCHAIN_DIR` (including Linux `systemd --user`) for multi-toolchain Go PoC runners. |
| `deepseekHarness` | Linux (optional) | Passed to `modules.deepseek-harness` (`enable`, `service.*`). |
| `dockerGhcr` | Linux (optional) | Passed to `modules.docker-ghcr` (`enable`, `githubUser`, `tokenFile`, `protonPassRef`); `host-secrets --only ghcr` publishes `tokenFile`. |
| `langfuse` | Linux (optional) | Tailscale Serve ingress ports (`enable`, `httpsPort`, `backendPort`) for a loopback Langfuse Compose stack. |
| `singBox` | Linux (optional) | Passed to `modules.sing-box` (`enable`, `listenPort`, `subscription.requestFile`, `nodesFile`, `routing.*`). |
| `hermesCredentialFile` | Linux (optional) | Destination path written by `host-secrets` and prepended to `hermes.environmentFiles`. |
| `sshReverseTunnel` | Linux (optional) | Passed to `modules.ssh-reverse-tunnel` (`relays.*` and `tunnels.*`). |

For unpushed machine-local `pi` or `hermes` overrides, create Git-ignored
`hosts/inventory.local.nix`, for example:

```nix
{
  laptop.pi.thinkingLevel = "high";
}
```

Omitted `pi` fields inherit, `null` clears a default, and `model` replaces
`provider` and `id` together. `hermes` overrides merge recursively. Other host
fields are rejected. `nix run .#deploy` loads `hosts/inventory.local.nix`
automatically when it exists and is non-empty; direct Nix commands use tracked
defaults unless passed `--override-input host-local "path:$PWD/hosts/inventory.local.nix" --no-write-lock-file`.

Module option types, defaults, and examples live directly in the owning Nix
module declarations (`modules/*/default.nix`, `modules/tailscale/options.nix`).

## Language tools

On a fresh account, run `rustup default stable` for work outside a pinned
project and `rustup component add rust-analyzer` if your editor uses it.

Use `pnpm` by default (`pnpm install`, `pnpm run`, `pnpm dlx`). Use `npm` only
when a project requires it (for example `npm ci` against `package-lock.json`).
When a project declares a Node version in `devEngines.runtime`, `pnpm install`
fetches it automatically.

## Module conventions

Compose shared choices in the owning profile and keep machine-specific lists in
`hosts/`. Only create a `modules/<name>/` directory when the feature has typed
options, runtime helpers, multi-file assets, or substantial standalone config;
inline one-off native `programs.*` or package additions directly in the owning
profile.

A single-entry feature exposes `default.nix`. Features targeting multiple
evaluators expose `home-manager.nix` and `nix-darwin.nix`. Declare
`_class = "homeManager"` or `"darwin"` in every module entry point and enforce
platform restrictions with assertions. Keep private helpers and tests beside
their module.

## Agent guidance

[Global guidance](../modules/ai-agents/global-guidelines.md) and machine context
from the home profiles are deployed together to Antigravity (`~/.gemini/GEMINI.md`),
Codex, Pi, and DeepSeek Harness. After editing guidance, rebuild, switch, and
start a new agent session. Skills under `~/.agents/skills` link directly to this
checkout; edits to existing skill files are live, while adding or removing
skills requires a rebuild and switch. See [AI agent maintenance](../modules/ai-agents/README.md).

## Validation

Run from the repository root. Register new files with Git before flake commands;
Git flakes ignore untracked paths. For Nix changes, run `nixfmt --check` on
every touched Nix file. Use `nix flake check --all-systems --no-build` as the
baseline evaluation; it does not build checks or complete Darwin closures.
Activated hosts persist `cache.numtide.com` in `nix.conf`; on an unactivated
host, prefer `nix run .#deploy -- build <host>` so binary cache options are
passed automatically.

| Change | Additional validation before switching |
| --- | --- |
| Shared Darwin or integrated Home Manager | `nix build --no-link .#darwinConfigurations.laptop.system .#darwinConfigurations.desktop.system` |
| One Darwin host | `nix run .#deploy -- build laptop` (or `desktop`) |
| Linux home profile | `nix flake check --all-systems --no-build`, plus `nix eval --raw .#homeConfigurations.<name>.activationPackage.drvPath` (and build on a Linux builder) |
| Exported package | `nix build --no-link .#<package>` |
| Runtime scripts, skills, or helpers | Build matching `.#checks.<system>.<check>` (`ai-agent-skills`, `deploy-runtime`, `docker-credential-ghcr`, `ensure-linger`, `hermes-runtime`, `host-secrets`, `sing-box-runtime`, `spotlight-exclusions`, `ssh-authorized-keys`, `ssh-reverse-tunnel`) |
