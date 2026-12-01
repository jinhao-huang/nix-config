# macOS Remote Login

Enables Apple's built-in SSH server for both Darwin profiles. See
[default.nix](default.nix) for the login policy and
[hosts/darwin.nix](../../../../hosts/darwin.nix) for authorized client keys.
User-managed `~/.ssh/authorized_keys` is ignored.

## Boundaries

- macOS's Remote Login user list is an additional access check. Full disk access
  is a separate permission.
- launchd owns TCP 22; `Port` and `ListenAddress` in `sshd_config` do not change
  the listener.
- When enabled, [Tailscale SSH](../../../../modules/tailscale/README.md) uses
  independent authorization.
- On macOS 26+, [FileVault SSH unlock](https://github.com/apple-oss-distributions/OpenSSH/blob/main/apple_ssh_and_filevault.7)
  uses password authentication before normal SSH config is available; test
  reboot and unlock separately.
