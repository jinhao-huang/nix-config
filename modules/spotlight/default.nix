{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.modules.spotlight;
  isValidPath =
    value: lib.hasPrefix "/" value && !(lib.hasInfix "\n" value) && !(lib.hasInfix "\r" value);
  helper = pkgs.callPackage ./helper.nix { };
  syncTool = pkgs.writeShellApplication {
    name = "sync-spotlight-exclusions";
    runtimeInputs = [ pkgs.python3 ];
    text = ''
      exec python3 ${./sync.py} "$@"
    '';
  };
  configFile = (pkgs.formats.json { }).generate "spotlight-exclusions.json" {
    inherit (cfg) exclusions;
  };
  stateFile = "${config.xdg.stateHome}/nix-config/spotlight-exclusions.json";
in
{
  _class = "homeManager";

  options.modules.spotlight = {
    enable = lib.mkEnableOption "declarative macOS Spotlight Search Privacy exclusions";

    exclusions = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      description = ''
        Absolute directory paths kept excluded from macOS Spotlight Search Privacy.
        Only paths previously managed by this module are removed automatically;
        undeclared entries are preserved and reported during activation.
      '';
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = pkgs.stdenv.hostPlatform.isDarwin;
        message = "modules.spotlight is only supported on macOS.";
      }
      {
        assertion = lib.all isValidPath cfg.exclusions;
        message = "Each path in modules.spotlight.exclusions must be a single-line absolute path.";
      }
    ];

    # No native Home Manager or public macOS CLI manages directory-level Spotlight
    # Search Privacy exclusions. Sync after writeBoundary through Metadata.framework
    # (dlopen/dlsym) with non-blocking fallback warnings if macOS restricts the API.
    home.activation.syncSpotlightExclusions = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      syncSpotlightArgs=(
        ${lib.escapeShellArgs [
          "--helper"
          (lib.getExe helper)
          "--state-file"
          stateFile
          "--config"
          configFile
        ]}
      )
      if [[ -v DRY_RUN ]]; then
        ${lib.getExe syncTool} "''${syncSpotlightArgs[@]}" --dry-run
      else
        ${lib.getExe syncTool} "''${syncSpotlightArgs[@]}"
      fi
    '';
  };
}
