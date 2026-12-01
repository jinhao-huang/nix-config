{ pkgs }:
pkgs.runCommand "sing-box-runtime-tests" { nativeBuildInputs = [ pkgs.python3 ]; } ''
  python3 ${./.}/tests.py
  touch "$out"
''
