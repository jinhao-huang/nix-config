{ pkgs }:
let
  mkHelper =
    tokenFile:
    pkgs.callPackage ./helper.nix {
      githubUser = "test-user";
      inherit tokenFile;
    };
in
pkgs.runCommand "docker-credential-ghcr-tests" { nativeBuildInputs = [ pkgs.python3 ]; } ''
  export HELPER_SCRIPT=${pkgs.lib.getExe (mkHelper "/tmp/placeholder-overridden-per-test")}
  python3 ${./tests.py}
  touch "$out"
''
