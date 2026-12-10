# Reverse SSH tunnel

Maintains an unprivileged reverse SSH tunnel from a NAT-bound Linux host to a
reachable Linux relay host without fixed loopback TCP ports or root access to
`/etc/ssh/sshd_config`.

## How it works

1. The target host connects to the relay over TCP 22, binds a fresh unique Unix
   socket (`s-<epoch>-<8hex>.sock`) under a private `0700` relay directory, and
   sends a periodic newline heartbeat (`15s` default) on stdin.
2. The relay's `authorized_keys` forced command (`publish.py`) validates the
   socket, atomically swaps `current.sock` via `os.replace`, and terminates the
   previous verified `sshd`/`sshd-session` (matching `boot_id`, UID, `comm`,
   and `starttime`) while explicitly unlinking its old socket.
3. If the target host disappears without a TCP FIN, the relay's heartbeat read
   times out (`60s` default), removes `current.sock` if still pointing to its
   own socket, unlinks its socket, and terminates its ancestor `sshd-session`.
4. Clients connect directly through OpenSSH native Unix-socket forwarding
   (`ssh -W <relay-state-dir>/current.sock <relay-host>`), keeping SSH
   end-to-end authenticated via `HostKeyAlias`.

## Prerequisites and security boundary

- The relay host's system `sshd` must allow Unix-socket forwarding
  (`AllowStreamLocalForwarding yes`, the OpenSSH default).
- The relay `authorized_keys` entry sets
  `restrict,port-forwarding,permitopen="127.0.0.1:0",command="..."`, blocking
  shells, arbitrary commands, and TCP local/dynamic forwarding. OpenSSH does
  not yet enforce `permitopen` on local Unix-socket forwarding, so treat the
  target's tunnel private key as privileged with respect to the relay user
  account; conversely, compromising the relay cannot compromise the target host
  because SSH authentication and `HostKeyAlias` verification remain end-to-end.

## Credentials and rotation

Relay host identity is pinned declaratively from tracked public host keys using
`HostKeyAlias` (no private IP in Git). The target's private tunnel key and
relay endpoint live in Proton Pass (`Dev` vault, Custom item so the macOS
Proton Pass SSH agent does not load the server tunnel key) and are published
with `nix run .#host-secrets -- <host>` (pass `--ssh-host <backup-alias>`
during initial bootstrap before the tunnel is online).

To generate or rotate a tunnel keypair from macOS without leaving a persistent
local private key:

1. Generate a commentless ED25519 keypair in a temporary `0700` directory with
   `ssh-keygen -t ed25519 -N "" -C ""`.
2. Store `Relay Host`, `Relay Port`, and `Private Key` in the Custom item
   referenced by `reverseTunnels.<name>.protonPassItem` in
   [hosts/default.nix](../../hosts/default.nix).
3. Update the tracked public key in [hosts/public-keys](../../hosts/public-keys)
   and delete the temporary directory.
4. Switch the relay host, publish secrets to the target host with
   `nix run .#host-secrets`, and switch or restart
   `ssh-reverse-tunnel-<name>.service` on the target host.

## Maintenance

```sh
systemctl --user status ssh-reverse-tunnel-iscas-r750xa
journalctl --user -u ssh-reverse-tunnel-iscas-r750xa -n 50 --no-pager
```
