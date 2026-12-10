{ pkgs }:
pkgs.runCommand "ssh-reverse-tunnel-tests"
  {
    nativeBuildInputs = [
      pkgs.python3
    ];
  }
  ''
    python3 ${./.}/tests.py
    touch "$out"
  ''
