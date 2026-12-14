{
  lib,
  stdenv,
}:
stdenv.mkDerivation {
  pname = "spotlight-exclusions-helper";
  version = "0.1.0";
  dontUnpack = true;

  buildPhase = ''
    runHook preBuild
    "$CC" -std=c11 -O2 -Wall -Wextra -Werror \
      -framework CoreFoundation \
      ${./helper.c} \
      -o spotlight-exclusions-helper
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p "$out/bin"
    cp spotlight-exclusions-helper "$out/bin/spotlight-exclusions-helper"
    runHook postInstall
  '';

  meta = {
    description = "Minimal macOS Spotlight Search Privacy helper using Metadata.framework";
    mainProgram = "spotlight-exclusions-helper";
    platforms = lib.platforms.darwin;
  };
}
