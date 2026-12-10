{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.ssh;
  readKeyLine = file: lib.trim (builtins.readFile file);
  isSingleLine = value: value != "" && !(lib.hasInfix "\n" value);

  unrestrictedKeyLines = map readKeyLine cfg.authorizedKeys.keyFiles;
  entryLines = map (
    entry:
    let
      keyLine = readKeyLine entry.keyFile;
    in
    if entry.options == [ ] then keyLine else "${lib.concatStringsSep "," entry.options} ${keyLine}"
  ) cfg.authorizedKeys.entries;
  authorizedKeyLines = unrestrictedKeyLines ++ entryLines;
  authorizedKeysFile = pkgs.writeText "authorized-keys" (lib.concatLines authorizedKeyLines);

  installAuthorizedKeys = pkgs.writeShellApplication {
    name = "install-authorized-keys";
    runtimeInputs = [ pkgs.coreutils ];
    text = builtins.readFile ./install-authorized-keys.sh;
  };

  hostKeyEntries = lib.filter (host: host ? hostKey) (lib.attrValues cfg.hosts);
  knownHostLines = map (
    host: "${host.hostKey.alias} ${readKeyLine host.hostKey.publicKeyFile}"
  ) hostKeyEntries;
  managedKnownHosts =
    if knownHostLines == [ ] then
      null
    else
      pkgs.writeText "ssh-known-hosts" (lib.concatLines knownHostLines);

  sshSettings = lib.mapAttrs (
    _: host:
    host.settings
    // lib.optionalAttrs (host ? identity) {
      IdentityFile = "${host.identity.publicKey}";
      IdentitiesOnly = true;
    }
    // lib.optionalAttrs (host ? identity && cfg.agentSocket != null) {
      IdentityAgent = cfg.agentSocket;
    }
  ) cfg.hosts;
in
{
  _class = "homeManager";

  options.modules.ssh = {
    hosts = lib.mkOption {
      type = lib.types.attrsOf lib.types.attrs;
      default = { };
      description = "SSH host entries added to programs.ssh.settings.";
    };
    agentSocket = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      description = "Agent socket for inventory identities; null uses SSH_AUTH_SOCK.";
    };
    authorizedKeys = {
      enable = lib.mkEnableOption "managing ~/.ssh/authorized_keys during activation";
      keyFiles = lib.mkOption {
        type = lib.types.listOf lib.types.path;
        default = [ ];
        description = "Unrestricted public key files installed into ~/.ssh/authorized_keys.";
      };
      entries = lib.mkOption {
        type = lib.types.listOf (
          lib.types.submodule {
            options = {
              options = lib.mkOption {
                type = lib.types.listOf lib.types.str;
                default = [ ];
                description = "OpenSSH authorized_keys options prepended to the key.";
              };
              keyFile = lib.mkOption {
                type = lib.types.path;
                description = "Public key file for this authorized_keys entry.";
              };
            };
          }
        );
        default = [ ];
        description = "Authorized key entries with optional OpenSSH key restrictions.";
      };
    };
  };

  config = {
    assertions = [
      {
        assertion =
          cfg.authorizedKeys.enable
          || (cfg.authorizedKeys.keyFiles == [ ] && cfg.authorizedKeys.entries == [ ]);
        message = "modules.ssh.authorizedKeys.keyFiles and entries require modules.ssh.authorizedKeys.enable = true.";
      }
      {
        assertion = lib.all isSingleLine authorizedKeyLines;
        message = "Each modules.ssh.authorizedKeys entry must resolve to a non-empty single line.";
      }
      {
        assertion = lib.all (entry: lib.all isSingleLine entry.options) cfg.authorizedKeys.entries;
        message = "Each option in modules.ssh.authorizedKeys.entries must be a non-empty single line.";
      }
      {
        assertion = lib.all isSingleLine knownHostLines;
        message = "Each hostKey entry in modules.ssh.hosts must resolve to a non-empty single line.";
      }
    ];

    home.activation.installAuthorizedKeys = lib.mkIf cfg.authorizedKeys.enable (
      # home.file links into the store, whose group-writable directory fails
      # OpenSSH StrictModes. Replace the old link before linkGeneration cleanup.
      lib.hm.dag.entryBetween [ "linkGeneration" ] [ "writeBoundary" ] ''
        run ${lib.getExe installAuthorizedKeys} ${
          lib.escapeShellArgs [
            authorizedKeysFile
            config.home.homeDirectory
          ]
        }
      ''
    );

    programs.ssh = {
      enable = true;
      enableDefaultConfig = false;
      includes = lib.optional pkgs.stdenv.isDarwin "~/.orbstack/ssh/config" ++ [
        "~/.ssh/config.local"
      ];
      settings = sshSettings // {
        "*" = {
          ForwardAgent = false;
          ServerAliveInterval = 30;
          ServerAliveCountMax = 3;
        }
        // lib.optionalAttrs (managedKnownHosts != null) {
          UserKnownHostsFile = "~/.ssh/known_hosts ${managedKnownHosts}";
        };
      };
    };
  };
}
