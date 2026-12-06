{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.tailscale;
  settings = import ./settings.nix {
    inherit lib;
    hostname = cfg.hostname;
    incomingEnabled = cfg.incoming.enable;
    sshEnabled = cfg.ssh.enable;
    serveEnabled = cfg.serve != { };
  };

  # The pinned nix-darwin service has no native preference options.
  tailscaleConfig = (pkgs.formats.json { }).generate "tailscale-ingress.json" settings;
in
{
  _class = "darwin";

  imports = [ ./options.nix ];

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = !config.services.tailscale.enable;
        message = "Use modules.tailscale or services.tailscale, not both.";
      }
    ];

    environment.systemPackages = [ cfg.package ];

    # The upstream service module also installs /etc/resolver/ts.net.
    # A userspace ingress must leave system routing and DNS to Surge.
    launchd.daemons = {
      tailscale-ingress = {
        command = lib.escapeShellArgs [
          (lib.getExe' cfg.package "tailscaled")
          "--tun=userspace-networking"
          "--statedir=/var/lib/tailscale-ingress"
          "--config=${tailscaleConfig}"
        ];
        serviceConfig = {
          Label = "com.tailscale.tailscaled";
          UserName = "root";
          RunAtLoad = true;
          KeepAlive = true;
          Umask = 63; # 0077 in octal.
        };
      };
    }
    // lib.mapAttrs' (
      name: entry:
      lib.nameValuePair "tailscale-serve-${name}" {
        serviceConfig = {
          ProgramArguments = lib.optional (entry.guard != null) (lib.getExe entry.guard) ++ [
            (lib.getExe' cfg.package "tailscale")
            "serve"
            "--yes"
            "--https=${toString entry.httpsPort}"
            entry.target
          ];
          KeepAlive = true;
          StandardErrorPath = "/var/log/tailscale-serve-${name}.log";
        };
      }
    ) cfg.serve;
  };
}
