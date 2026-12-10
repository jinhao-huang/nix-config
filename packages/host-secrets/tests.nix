{ pkgs }:
pkgs.runCommand "host-secrets-tests"
  {
    nativeBuildInputs = [
      pkgs.bashNonInteractive
      pkgs.coreutils
      pkgs.openssh
      pkgs.python3
    ];
  }
  ''
    python3 ${./.}/tests.py
    touch "$out"
  ''
