{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.docker-ghcr;
  isPrivateAbsPath = path: lib.hasPrefix "/" path && !(lib.hasPrefix "/nix/store/" path);
  helper = pkgs.callPackage ./helper.nix {
    inherit (cfg) githubUser tokenFile;
  };
in
{
  _class = "homeManager";

  options.modules.docker-ghcr = {
    enable = lib.mkEnableOption "Docker authentication to GHCR using a host-secrets token file";
    githubUser = lib.mkOption {
      type = lib.types.strMatching "[A-Za-z0-9][A-Za-z0-9-]*";
      example = "example-user";
      description = ''
        GitHub account paired with the private GHCR read:packages token file.
      '';
    };
    tokenFile = lib.mkOption {
      type = lib.types.str;
      default = "${config.home.homeDirectory}/.config/nix-config/docker-ghcr/token";
      description = ''
        Absolute mode-0600 file outside the Nix store containing the classic PAT
        (read:packages scope only) published by `nix run .#host-secrets -- <host> --only ghcr`.
      '';
    };
    protonPassRef = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      example = "pass://Dev/GitHub GHCR Read Packages/token";
      description = ''
        Proton Pass item field reference read on macOS by `host-secrets` when
        publishing `tokenFile` to this host.
      '';
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = isPrivateAbsPath cfg.tokenFile;
        message = "modules.docker-ghcr.tokenFile must be an absolute path outside the Nix store.";
      }
    ];

    programs.docker-cli = {
      enable = true;
      configDir = ".docker";
      settings.credHelpers."ghcr.io" = "ghcr";
    };
    home.packages = [ helper ];
  };
}
