{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.ssh-reverse-tunnel;
  isEnabled = cfg.relays != { } || cfg.tunnels != { };
  maxSunPathBytes = 104;
  sampleSocketName = "s-9999999999-ffffffff.sock";
  isPrivateAbsPath = path: lib.hasPrefix "/" path && !(lib.hasPrefix "${builtins.storeDir}/" path);
  socketPathLength = dir: builtins.stringLength "${lib.removeSuffix "/" dir}/${sampleSocketName}";
  readKeyLine = file: lib.trim (builtins.readFile file);

  relayPublishScript =
    name: relay:
    pkgs.writeShellApplication {
      name = "ssh-reverse-tunnel-publish-${name}";
      text = ''
        exec ${lib.getExe pkgs.python3} ${./publish.py} \
          --state-dir ${lib.escapeShellArg relay.stateDir} \
          --heartbeat-timeout ${lib.escapeShellArg (toString relay.heartbeatTimeout)} \
          --stale-seconds ${lib.escapeShellArg (toString relay.staleSocketSeconds)}
      '';
    };

  tunnelClientScript =
    name: tunnel:
    let
      knownHostsFile = pkgs.writeText "ssh-reverse-tunnel-${name}-known-hosts" ''
        ${tunnel.relayHostKeyAlias} ${readKeyLine tunnel.relayHostKeyFile}
      '';
    in
    pkgs.writeShellApplication {
      name = "ssh-reverse-tunnel-client-${name}";
      text = ''
        exec ${lib.getExe pkgs.python3} ${./client.py} \
          --ssh ${lib.escapeShellArg (lib.getExe' pkgs.openssh "ssh")} \
          --credentials-dir ${lib.escapeShellArg tunnel.credentialsDir} \
          --known-hosts ${lib.escapeShellArg knownHostsFile} \
          --relay-user ${lib.escapeShellArg tunnel.relayUser} \
          --relay-host-key-alias ${lib.escapeShellArg tunnel.relayHostKeyAlias} \
          --remote-state-dir ${lib.escapeShellArg tunnel.remoteStateDir} \
          --local-target ${lib.escapeShellArg tunnel.localTarget} \
          --heartbeat-interval ${lib.escapeShellArg (toString tunnel.heartbeatInterval)}
      '';
    };

  relayEntries = lib.mapAttrsToList (
    name: relay:
    let
      publishScript = relayPublishScript name relay;
    in
    {
      options = [
        "restrict"
        "port-forwarding"
        ''permitopen="127.0.0.1:0"''
        ''command="${lib.getExe publishScript}"''
      ];
      keyFile = relay.publicKeyFile;
    }
  ) cfg.relays;

  relayStateDirs = lib.mapAttrsToList (_: relay: relay.stateDir) cfg.relays;
in
{
  _class = "homeManager";

  options.modules.ssh-reverse-tunnel = {
    relays = lib.mkOption {
      type = lib.types.attrsOf (
        lib.types.submodule {
          options = {
            stateDir = lib.mkOption {
              type = lib.types.str;
              description = ''
                Private 0700 directory on the relay host holding dynamic Unix
                sockets and the atomic current.sock symlink.
              '';
            };
            publicKeyFile = lib.mkOption {
              type = lib.types.path;
              description = "Dedicated tunnel public key authorized for this relay.";
            };
            heartbeatTimeout = lib.mkOption {
              type = lib.types.ints.positive;
              default = 60;
              description = "Seconds without client heartbeat before cleaning up current.sock and terminating the zombie sshd session.";
            };
            staleSocketSeconds = lib.mkOption {
              type = lib.types.ints.positive;
              default = 120;
              description = "Minimum age in seconds before unreferenced crash-leftover socket files are swept.";
            };
          };
        }
      );
      default = { };
      description = "Reverse SSH tunnel relay endpoints hosted by this Linux account.";
    };

    tunnels = lib.mkOption {
      type = lib.types.attrsOf (
        lib.types.submodule {
          options = {
            relayUser = lib.mkOption {
              type = lib.types.str;
              description = "SSH username on the relay host.";
            };
            relayHostKeyAlias = lib.mkOption {
              type = lib.types.str;
              description = "Logical HostKeyAlias pinned against relayHostKeyFile.";
            };
            relayHostKeyFile = lib.mkOption {
              type = lib.types.path;
              description = "Public SSH host key file of the relay host.";
            };
            remoteStateDir = lib.mkOption {
              type = lib.types.str;
              description = "Private 0700 state directory on the relay host where unique sockets are bound.";
            };
            localTarget = lib.mkOption {
              type = lib.types.str;
              default = "127.0.0.1:22";
              description = "Local host:port target exposed through the reverse tunnel.";
            };
            credentialsDir = lib.mkOption {
              type = lib.types.str;
              description = "Private 0700 directory containing relay.env and id_ed25519 (0600).";
            };
            heartbeatInterval = lib.mkOption {
              type = lib.types.ints.positive;
              default = 15;
              description = "Seconds between newline heartbeats written to the relay publish command.";
            };
          };
        }
      );
      default = { };
      description = "Persistent reverse SSH tunnels initiated by this Linux account.";
    };
  };

  config = lib.mkIf isEnabled {
    assertions = [
      (lib.hm.assertions.assertPlatform "modules.ssh-reverse-tunnel" pkgs lib.platforms.linux)
    ]
    ++ lib.mapAttrsToList (name: relay: {
      assertion = isPrivateAbsPath relay.stateDir && socketPathLength relay.stateDir <= maxSunPathBytes;
      message = "modules.ssh-reverse-tunnel.relays.${name}.stateDir must be a non-store absolute path leaving room for <= ${toString maxSunPathBytes}-byte Unix socket paths.";
    }) cfg.relays
    ++ lib.mapAttrsToList (name: tunnel: {
      assertion =
        isPrivateAbsPath tunnel.remoteStateDir && socketPathLength tunnel.remoteStateDir <= maxSunPathBytes;
      message = "modules.ssh-reverse-tunnel.tunnels.${name}.remoteStateDir must be a non-store absolute path leaving room for <= ${toString maxSunPathBytes}-byte Unix socket paths.";
    }) cfg.tunnels
    ++ lib.mapAttrsToList (name: tunnel: {
      assertion = isPrivateAbsPath tunnel.credentialsDir;
      message = "modules.ssh-reverse-tunnel.tunnels.${name}.credentialsDir must be an absolute path outside the Nix store.";
    }) cfg.tunnels;

    modules.ssh.authorizedKeys.entries = relayEntries;

    home.activation.ensureSshReverseTunnelRelayDirs = lib.mkIf (relayStateDirs != [ ]) (
      lib.hm.dag.entryAfter [ "writeBoundary" ] (
        lib.concatMapStringsSep "\n" (
          dir: "run ${lib.getExe' pkgs.coreutils "install"} -d -m 0700 -- ${lib.escapeShellArg dir}"
        ) relayStateDirs
      )
    );

    systemd.user.services = lib.mapAttrs' (
      name: tunnel:
      let
        clientScript = tunnelClientScript name tunnel;
      in
      lib.nameValuePair "ssh-reverse-tunnel-${name}" {
        Unit = {
          Description = "Reverse SSH tunnel (${name})";
          After = [ "network-online.target" ];
          ConditionPathExists = [
            "${tunnel.credentialsDir}/relay.env"
            "${tunnel.credentialsDir}/id_ed25519"
          ];
          StartLimitIntervalSec = 0;
          # Restart atomically so an interrupted activation never leaves the tunnel stopped.
          X-SwitchMethod = "restart";
        };
        Service = {
          EnvironmentFile = "${tunnel.credentialsDir}/relay.env";
          ExecStart = lib.getExe clientScript;
          UMask = "0077";
          NoNewPrivileges = true;
          Restart = "always";
          RestartSec = "5s";
          RestartSteps = 4;
          RestartMaxDelaySec = "60s";
        };
        Install.WantedBy = [ "default.target" ];
      }
    ) cfg.tunnels;
  };
}
