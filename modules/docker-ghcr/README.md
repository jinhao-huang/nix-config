# GHCR authentication through `host-secrets`

This module authenticates `docker pull` / `docker compose pull` against
`ghcr.io` using a dedicated `read:packages`-only classic PAT stored in Proton
Pass and published by `host-secrets` to a mode-`0600` file outside the Nix
store. Home Manager installs `docker-credential-ghcr` and configures
`credHelpers."ghcr.io" = "ghcr"` in `~/.docker/config.json`; Docker and Compose
remain host-provided.

> [!IMPORTANT]
> Do **not** run `gh auth login --web --scopes read:packages` on shared Linux
> hosts: GitHub CLI's web OAuth flow always attaches `repo`, `read:org`, and
> `gist`, exposing every private code repository on the account. Decoupling
> GHCR from `gh` keeps shared hosts at zero repository scope.

## Configure

Enable per host in [hosts/linux.nix](../../hosts/linux.nix):

```nix
dockerGhcr = {
  enable = true;
  githubUser = "example-user";
  tokenFile = "${homeDirectory}/.config/nix-config/docker-ghcr/token";
  protonPassRef = "pass://Dev/GitHub GHCR Read Packages/token";
};
```

## Create and publish the token

1. Create a GitHub **Personal access token (classic)** with **only** the
   `read:packages` scope (no `repo`, `gist`, or `read:org`).
2. Save the token in Proton Pass (`Dev` vault) under the item and field
   referenced by `dockerGhcr.protonPassRef` (for example item
   `GitHub GHCR Read Packages`, field `token`).
3. From a Mac signed in to Proton Pass, publish the token atomically (`0700`
   directory, `0600` file) to the Linux host:

   ```sh
   nix run .#host-secrets -- iscas-r750xa --only ghcr
   ```

4. Pull images normally with `docker compose pull` (without sudo).

## Credential lifecycle

- **Rotate**: update the token in Proton Pass and re-run
  `nix run .#host-secrets -- <host> --only ghcr`.
- **Revoke**: delete the token on GitHub and remove `tokenFile` on the host.
- Do not run `docker login` / `docker logout` for GHCR, and do not run
  `docker-credential-ghcr get` manually (its output contains the token).

Run protocol tests:

```sh
nix build --no-link .#checks.x86_64-linux.docker-credential-ghcr
```
