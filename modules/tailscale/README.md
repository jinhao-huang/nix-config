# Tailscale ingress on macOS

Runs a userspace Tailscale daemon for inbound access while Surge handles egress.
System routing, DNS, and the shared Surge profile remain unchanged. This module
avoids the `/etc/resolver/ts.net` file installed by nix-darwin's
`services.tailscale`.

## Enroll and connect

After [macOS first activation](../../docs/darwin.md#first-activation), enroll
once without modifying locked preferences:

```sh
sudo tailscale debug localapi POST login-interactive
sudo tailscale status --json
```

Retry `status --json` after a few seconds if `AuthURL` is empty, open the URL to
approve the device, and confirm `BackendState` becomes `Running`. Connect using
`sudo tailscale ip -4`.

Ordinary TCP/UDP traffic is forwarded to `127.0.0.1` on the same port, so
restrict peer access with tailnet grants. Both Macs disable Tailscale SSH and
forward TCP 22 to [macOS Remote Login](../../profiles/system/darwin/remote-login/README.md).

## Hermes over HTTPS

The `desktop` host exposes the [Hermes Dashboard](../hermes/README.md) through
`modules.tailscale.serve.hermes` (launchd daemon `tailscale-serve-hermes`):

- Ensure the [shared Dashboard login](../hermes/README.md#secrets-and-activation)
  exists in Proton Pass.
- Enable MagicDNS and HTTPS certificates in the tailnet, and confirm
  `Self.DNSName` matches `tailnetHost`.
- Keep the macOS user logged in so the Hermes LaunchAgent runs. Serve waits for
  the password-protected Dashboard before publishing the endpoint.
- Confirm with `sudo tailscale serve status`, grant TCP `9119` to your identity
  (restrict direct access to `19119`), and open `https://<node>.ts.net:9119/chat`.
  Logs: `/var/log/tailscale-serve-hermes.log`.

## Zed remote development

Built-in Tailscale SSH is disabled because of its macOS
[exit-status bug](https://github.com/tailscale/tailscale/issues/18256). Once
fixed upstream, set `modules.tailscale.ssh.enable = true` in
[profiles/system/darwin/default.nix](../../profiles/system/darwin/default.nix)
and verify `ssh -o ControlPath=none -T user@host 'exit 37'` returns `37`.

## Maintain

Both platform modules use `pkgs.tailscale` from `nixpkgs` by default. Native
preferences stay locked unless at least one `modules.tailscale.serve.<name>`
entry is declared. Node identity and state live in `/var/lib/tailscale-ingress`.

```sh
sudo launchctl print system/com.tailscale.tailscaled
sudo tailscale debug daemon-logs
```
