{
  pkgs,
  llmAgents,
}:
let
  system = pkgs.stdenv.hostPlatform.system;
  hermesPackage = llmAgents.packages.${system}.hermes-agent;
  hermesPython = llmAgents.inputs.nixpkgs.legacyPackages.${system}.python3;
  stockPython = hermesPackage.pythonEnv;
  hermesVenv = stockPython.override (args: {
    postBuild = (args.postBuild or "") + ''
      printf '%s\n' ${hermesPackage.unwrapped}/${hermesPython.sitePackages} > "$out/${hermesPython.sitePackages}/hermes.pth"
    '';
  });
in
pkgs.symlinkJoin {
  inherit (hermesPackage) name meta;
  paths = [ hermesPackage ];
  # Subprocesses launched via HERMES_PYTHON import Hermes modules without PYTHONPATH.
  postBuild = ''
    rm -rf "$out/libexec"
    mkdir -p "$out/libexec/hermes-agent"
    for program in hermes hermes-agent hermes-acp; do
      rm -f "$out/bin/$program"
      substitute ${hermesPackage}/libexec/hermes-agent/"$program" "$out/libexec/hermes-agent/$program" \
        --replace-fail "#!${stockPython}/bin/python3" "#!${hermesVenv}/bin/python3" \
        --replace-fail "${hermesPackage}/bin/$program" "$out/bin/$program"
      chmod +x "$out/libexec/hermes-agent/$program"
      substitute ${hermesPackage}/bin/"$program" "$out/bin/$program" \
        --replace-fail "export HERMES_PYTHON='${stockPython}/bin/python3'" \
                       "export HERMES_PYTHON='${hermesVenv}/bin/python3'" \
        --replace-fail "${hermesPackage}/libexec/hermes-agent/$program" \
                       "$out/libexec/hermes-agent/$program"
      chmod +x "$out/bin/$program"
    done
  '';
  passthru = {
    inherit (hermesPackage) version;
    inherit hermesVenv;
  };
}
