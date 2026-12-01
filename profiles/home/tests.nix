{ pkgs }:
pkgs.runCommand "ensure-linger-tests"
  {
    nativeBuildInputs = [
      pkgs.bashNonInteractive
      pkgs.coreutils
      pkgs.python3
    ];
  }
  ''
    python3 ${./.}/test-ensure-linger.py
    touch "$out"
  ''
