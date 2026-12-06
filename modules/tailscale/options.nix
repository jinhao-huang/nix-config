{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.tailscale;
  servePorts = map (entry: entry.httpsPort) (lib.attrValues cfg.serve);
in
{
  options.modules.tailscale = {
    enable = lib.mkEnableOption "a userspace Tailscale daemon";

    package = lib.mkPackageOption pkgs "tailscale" { };

    hostname = lib.mkOption {
      type = lib.types.nullOr (lib.types.strMatching "[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?");
      default = null;
      example = "iscas-square";
      description = ''
        Optional node hostname reported to the Tailscale control plane. Null
        uses the host operating system hostname.
      '';
    };

    incoming.enable = lib.mkEnableOption ''
      incoming tailnet connections to local services. Userspace networking
      forwards ordinary TCP/UDP traffic to loopback; tailnet access rules must
      restrict which peers and ports can connect
    '';

    ssh.enable = lib.mkEnableOption ''
      Tailscale SSH. Requires incoming.enable plus tailnet rules allowing TCP 22
      and SSH access for the local account
    '';

    serve = lib.mkOption {
      type = lib.types.attrsOf (
        lib.types.submodule {
          options = {
            httpsPort = lib.mkOption {
              type = lib.types.ints.between 1 65535;
              default = 443;
              example = 8443;
              description = "Tailnet HTTPS port for this Tailscale Serve mapping.";
            };
            target = lib.mkOption {
              type = lib.types.strMatching "http://127[.]0[.]0[.]1:[0-9]+";
              example = "http://127.0.0.1:3081";
              description = "Loopback HTTP backend exposed for the lifetime of the Serve process.";
            };
            guard = lib.mkOption {
              type = lib.types.nullOr lib.types.package;
              default = null;
              description = "Optional wrapper executable run before tailscale serve to verify backend readiness.";
            };
          };
        }
      );
      default = { };
      description = ''
        Named tailnet-only HTTPS reverse proxies. Enabling any mapping requires
        incoming.enable, MagicDNS, tailnet HTTPS certificates, and unlocks
        native daemon preferences so foreground Serve processes can manage their
        mappings; Nix reapplies preferences on daemon startup.
      '';
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = cfg.ssh.enable -> cfg.incoming.enable;
        message = "modules.tailscale.ssh.enable requires modules.tailscale.incoming.enable.";
      }
      {
        assertion = (cfg.serve != { }) -> cfg.incoming.enable;
        message = "Tailscale Serve requires incoming tailnet connections.";
      }
      {
        assertion = lib.length (lib.unique servePorts) == lib.length servePorts;
        message = "Tailscale Serve HTTPS ports must be distinct.";
      }
    ];
  };
}
