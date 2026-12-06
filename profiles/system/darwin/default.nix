{
  config,
  configurationRevision,
  host,
  lib,
  pkgs,
  ...
}:
let
  hermesConstants = import ../../../modules/hermes/constants.nix;
  hermes = config.home-manager.users.${host.username}.services.hermes-agent;
  serveHermes = host ? tailnetHost && hermes.enable && hermes.backend.mode == "dashboard";
  hermesHttpsPort = hermesConstants.dashboardHttpsPort;
  hermesUrl = "https://${host.tailnetHost}:${toString hermesHttpsPort}";
  hermesTarget = "http://127.0.0.1:${toString hermes.backend.port}";
in
{
  imports = [
    ./homebrew.nix
    ./preferences.nix
    ./remote-login
    ../../../modules/tailscale/nix-darwin.nix
  ];

  modules.tailscale = {
    enable = true;
    hostname = lib.mkIf (host ? tailnetHost) (builtins.head (lib.splitString "." host.tailnetHost));
    incoming.enable = true;
    ssh.enable = false;
    serve.hermes = lib.mkIf serveHermes {
      httpsPort = hermesHttpsPort;
      target = hermesTarget;
      # nix-darwin loads system jobs before Home Manager updates the Dashboard.
      guard = import ../../../modules/hermes/serve-guard.nix {
        inherit lib pkgs;
        url = hermesUrl;
        target = hermesTarget;
      };
    };
  };

  assertions = lib.optional serveHermes {
    assertion =
      hermes.backend.host == "127.0.0.1"
      && hermes.backend.port != hermesHttpsPort
      && hermes.settings.dashboard.public_url == hermesUrl;
    message = "Hermes Serve requires the configured tailnet URL and a separate loopback port.";
  };

  nix.package = pkgs.lixPackageSets.stable.lix;
  nix.settings = {
    experimental-features = [
      "nix-command"
      "flakes"
    ];
    trusted-users = [ host.username ];
  };

  # Set Git commit hash for darwin-version.
  system.configurationRevision = configurationRevision;

  system.primaryUser = host.username;

  # Used for backwards compatibility, please read the changelog before changing.
  # $ darwin-rebuild changelog
  system.stateVersion = 6;

  # The platform the configuration will be used on.
  nixpkgs.hostPlatform = host.system;

  users.users.${host.username}.home = host.homeDirectory;
}
