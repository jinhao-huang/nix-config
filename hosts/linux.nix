{ sshKeys, sshHosts }:
{
  iscas-r750xa = rec {
    system = "x86_64-linux";
    username = "huangjh";
    homeDirectory = "/home/huangjh";
    tailnetHost = sshHosts.iscas-r750xa.settings.HostName;
    authorizedKeyFiles = [ sshKeys.cas ];
    dockerGhcr = {
      enable = true;
      githubUser = "jinhao-huang";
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
  };

  iscas-square = rec {
    system = "x86_64-linux";
    username = "huangjh26";
    homeDirectory = "/home/huangjh26";
    tailnetHost = sshHosts.iscas-square.settings.HostName;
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
  };
}
