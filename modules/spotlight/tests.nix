{
  lib,
  pkgs,
}:
let
  helper = lib.optionalAttrs pkgs.stdenv.hostPlatform.isDarwin {
    REAL_HELPER = lib.getExe (pkgs.callPackage ./helper.nix { });
  };
in
pkgs.runCommand "spotlight-exclusions-tests"
  (
    {
      nativeBuildInputs = [ pkgs.python3 ];
      SYNC_SCRIPT = ./sync.py;
    }
    // helper
  )
  ''
    python3 ${./tests.py}
    touch "$out"
  ''
