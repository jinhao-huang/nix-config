# GHCR authentication through GitHub CLI

This module uses `gh` credentials to pull private images from GHCR. Home
Manager installs `docker-credential-ghcr` and configures
`credHelpers."ghcr.io" = "ghcr"` in `~/.docker/config.json`; Docker and Compose
remain host-provided. Enable per host in [hosts/linux.nix](../../hosts/linux.nix):

```nix
dockerGhcr = {
  enable = true;
  githubUser = "example-user";
};
```

Tokens stay in `gh`'s runtime credential storage and never enter Docker config
or the Nix store.

## Authenticate

After [Linux first activation](../../docs/linux.md#first-activation), log in as
the configured GitHub account (prefix `gh` commands with `with-proxy` if needed):

```sh
github_user=example-user
gh auth login --hostname github.com --web \
  --git-protocol ssh --skip-ssh-key --scopes read:packages
gh auth status --hostname github.com
```

With an existing login, add the scope instead:

```sh
gh auth switch --hostname github.com --user "$github_user"
gh auth refresh --hostname github.com --scopes read:packages
```

Then pull images normally with `docker compose pull` (without sudo).

## Credential lifecycle

Use `gh` for login, reauthorization, and logout (`gh auth logout --hostname github.com --user "$github_user"`);
do not run `docker login` or `docker logout` for GHCR, and do not run
`docker-credential-ghcr get` manually (its output contains the token).

Run protocol tests:

```sh
nix build --no-link .#checks.x86_64-linux.docker-credential-ghcr
```
