{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.tailscale;
  proxyAddress = "127.0.0.1:1055";
  settings = import ./settings.nix {
    inherit lib;
    hostname = cfg.hostname;
    incomingEnabled = cfg.incoming.enable;
    sshEnabled = cfg.ssh.enable;
    serveEnabled = cfg.serve != { };
  };

  # Home Manager has tray clients but no native tailscaled service module.
  tailscaleConfig = (pkgs.formats.json { }).generate "tailscale-user.json" (
    settings
    // {
      netfilterMode = "off";
    }
  );

  userClient = pkgs.writeShellApplication {
    name = "tailscale-user";
    text = ''
      exec ${lib.getExe' cfg.package "tailscale"} \
        --socket="''${XDG_RUNTIME_DIR:?XDG_RUNTIME_DIR is not set}/tailscale/tailscaled.sock" "$@"
    '';
  };
in
{
  _class = "homeManager";

  imports = [ ./options.nix ];

  options.modules.tailscale = {
    outboundProxy.enable = lib.mkEnableOption ''
      a local SOCKS5 and HTTP proxy for outgoing tailnet connections on
      127.0.0.1:1055. Available on Linux; this does not select an exit node
    '';

    serve = lib.mkOption {
      type = lib.types.attrsOf (
        lib.types.submodule {
          options.systemdUnits = lib.mkOption {
            type = lib.types.listOf lib.types.str;
            default = [ ];
            description = "Additional systemd user units this Serve service binds to and starts after.";
          };
        }
      );
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      (lib.hm.assertions.assertPlatform "modules.tailscale" pkgs lib.platforms.linux)
    ];

    home.packages = [
      cfg.package
      userClient
    ];

    systemd.user.services = {
      tailscaled = {
        Unit = {
          Description = "Tailscale userspace networking";
          # Restart atomically so an interrupted SSH session never leaves tailscaled stopped.
          X-SwitchMethod = "restart";
        };
        Service = {
          ExecStart = lib.escapeShellArgs (
            [
              (lib.getExe' cfg.package "tailscaled")
              "--tun=userspace-networking"
              "--port=0"
              "--statedir=%S/tailscale"
              "--socket=%t/tailscale/tailscaled.sock"
              "--config=${tailscaleConfig}"
            ]
            ++ lib.optionals cfg.outboundProxy.enable [
              "--socks5-server=${proxyAddress}"
              "--outbound-http-proxy-listen=${proxyAddress}"
            ]
          );
          StateDirectory = "tailscale";
          StateDirectoryMode = "0700";
          RuntimeDirectory = "tailscale";
          RuntimeDirectoryMode = "0700";
          UMask = "0077";
          Restart = "on-failure";
          RestartSec = 5;
        };
        Install.WantedBy = [ "default.target" ];
      };
    }
    // lib.mapAttrs' (
      name: entry:
      let
        boundUnits = [ "tailscaled.service" ] ++ entry.systemdUnits;
      in
      # tailscaled's native config has no node Serve mapping. Each foreground
      # CLI process owns its mapping for its lifetime and removes it on exit.
      lib.nameValuePair "tailscale-serve-${name}" {
        Unit = {
          Description = "Tailnet HTTPS reverse proxy (${name})";
          After = [ "default.target" ] ++ boundUnits;
          Requires = boundUnits;
          PartOf = boundUnits;
          StartLimitIntervalSec = 0;
        };
        Service = {
          ExecStart = lib.escapeShellArgs (
            lib.optional (entry.guard != null) (lib.getExe entry.guard)
            ++ [
              (lib.getExe' cfg.package "tailscale")
              "--socket=%t/tailscale/tailscaled.sock"
              "serve"
              "--yes"
              "--https=${toString entry.httpsPort}"
              entry.target
            ]
          );
          UMask = "0077";
          NoNewPrivileges = true;
          Restart = "always";
          RestartSec = 5;
        };
        # sd-switch starts newly installed units through active targets.
        Install.WantedBy = [ "default.target" ] ++ boundUnits;
      }
    ) cfg.serve;
  };
}
