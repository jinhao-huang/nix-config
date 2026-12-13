{
  mkTailnetHost,
  reverseTunnels,
  sshKeys,
}:
let
  r750xaTunnel = reverseTunnels.iscas-r750xa;
in
{
  iscas-r750xa = rec {
    system = "x86_64-linux";
    username = "huangjh";
    homeDirectory = "/home/huangjh";
    flawsDir = "${homeDirectory}/projects/flaws";
    goToolchainDir = "${homeDirectory}/projects/codescout/cache/go-toolchain";
    tailnetHost = mkTailnetHost "iscas-r750xa";
    authorizedKeyFiles = [ sshKeys.cas ];
    dockerGhcr = {
      enable = true;
      githubUser = "jinhao-huang";
      tokenFile = "${homeDirectory}/.config/nix-config/docker-ghcr/token";
      protonPassRef = "pass://Dev/GitHub GHCR Read Packages/token";
    };
    pi = { };
    deepseekHarness = {
      enable = true;
      service.enable = true;
    };
    hermesCredentialFile = "${homeDirectory}/.config/nix-config/hermes.env";
    hermes = {
      enable = true;
      backend.mode = "dashboard";
    };
    langfuse = {
      enable = true;
      httpsPort = 3000;
      backendPort = 13000;
    };
    singBox = {
      enable = true;
      listenPort = 21009;
      subscription.requestFile = "${homeDirectory}/.config/sing-box/subscription.curl";
      routing.directDomainSuffixes = [ "internal" ];
    };
    sshReverseTunnel.tunnels.iscas-r750xa = {
      relayUser = r750xaTunnel.relayUser;
      relayHostKeyAlias = r750xaTunnel.relayHostKeyAlias;
      relayHostKeyFile = r750xaTunnel.relayHostKeyFile;
      remoteStateDir = r750xaTunnel.stateDir;
      localTarget = "127.0.0.1:22";
      credentialsDir = "${homeDirectory}/.config/nix-config/ssh-reverse-tunnel/iscas-r750xa";
    };
  };

  iscas-square = rec {
    system = "x86_64-linux";
    username = r750xaTunnel.relayUser;
    homeDirectory = r750xaTunnel.relayHomeDirectory;
    tailnetHost = mkTailnetHost "iscas-square";
    authorizedKeyFiles = [
      sshKeys.cas
      sshKeys.square
    ];
    pi = { };
    singBox = {
      enable = true;
      listenPort = 21009;
      subscription.requestFile = "${homeDirectory}/.config/sing-box/subscription.curl";
      routing.directDomainSuffixes = [ "internal" ];
    };
    sshReverseTunnel.relays.iscas-r750xa = {
      stateDir = r750xaTunnel.stateDir;
      publicKeyFile = r750xaTunnel.publicKeyFile;
    };
  };
}
