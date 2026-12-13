{
  lib,
  writeShellApplication,
  writeText,
  python3,
  protonPass,
  openssh,
  linuxHosts,
  reverseTunnels,
}:
let
  hermesConstants = import ../../modules/hermes/constants.nix;
  refsForHermes =
    host:
    hermesConstants.modelKeyReferences
    // lib.optionalAttrs (
      (host.hermes.backend.mode or "none") == "dashboard"
    ) hermesConstants.dashboardAuthReferences;

  hermesSecretsFor =
    host:
    lib.optional ((host.hermes.enable or false) && host ? tailnetHost && host ? hermesCredentialFile) {
      kind = "env-quoted";
      group = "hermes";
      path = host.hermesCredentialFile;
      fields = refsForHermes host;
    };

  tunnelSecretsFor =
    hostName: host:
    let
      hostTunnels = (host.sshReverseTunnel or { }).tunnels or { };
      matching = lib.filterAttrs (
        tunnelName: tunnel: tunnel.targetHost == hostName && hostTunnels ? ${tunnelName}
      ) reverseTunnels;
    in
    lib.concatLists (
      lib.mapAttrsToList (
        tunnelName: tunnel:
        let
          credDir = hostTunnels.${tunnelName}.credentialsDir;
        in
        [
          {
            kind = "env-plain";
            group = "tunnel";
            path = "${credDir}/relay.env";
            fields = {
              TUNNEL_RELAY_HOST = "${tunnel.protonPassItem}/Relay Host";
              TUNNEL_RELAY_PORT = "${tunnel.protonPassItem}/Relay Port";
            };
          }
          {
            kind = "ssh-private-key";
            group = "tunnel";
            path = "${credDir}/id_ed25519";
            reference = "${tunnel.protonPassItem}/Private Key";
            expectedPublicKey = lib.trim (builtins.readFile tunnel.publicKeyFile);
          }
        ]
      ) matching
    );

  ghcrSecretsFor =
    host:
    let
      ghcr = host.dockerGhcr or { };
      tokenFile = ghcr.tokenFile or "${host.homeDirectory}/.config/nix-config/docker-ghcr/token";
    in
    lib.optional ((ghcr.enable or false) && (ghcr.protonPassRef or null) != null) {
      kind = "plain-secret";
      group = "ghcr";
      path = tokenFile;
      reference = ghcr.protonPassRef;
    };

  rawTargets = lib.mapAttrs (name: host: {
    username = host.username;
    defaultSshHost = name;
    secrets = hermesSecretsFor host ++ tunnelSecretsFor name host ++ ghcrSecretsFor host;
  }) linuxHosts;

  targets = lib.filterAttrs (_: target: target.secrets != [ ]) rawTargets;
  inventory = writeText "host-secret-targets.json" (builtins.toJSON targets);
in
writeShellApplication {
  name = "host-secrets";
  text = ''
    exec ${lib.getExe python3} ${./publish.py} ${inventory} \
      ${lib.getExe' protonPass "pass-cli"} \
      ${lib.getExe' openssh "ssh"} \
      ${lib.getExe' openssh "ssh-keygen"} "$@"
  '';
}
