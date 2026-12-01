{
  pkgs,
  llmAgents,
}:
let
  system = pkgs.stdenv.hostPlatform.system;
  hermesPackage = llmAgents.packages.${system}.hermes-agent;
  hermesPython = llmAgents.inputs.nixpkgs.legacyPackages.${system}.python3;
  stockPython = hermesPython.withPackages (_: hermesPackage.dependencies);
  hermesVenv = stockPython.override (args: {
    extraLibs = args.extraLibs ++ [ hermesPython.pkgs.packaging ];
    postBuild = ''
      printf '%s\n' ${hermesPackage}/${hermesPython.sitePackages} > "$out/${hermesPython.sitePackages}/hermes.pth"
    '';
  });
in
pkgs.symlinkJoin {
  inherit (hermesPackage) name meta;
  paths = [ hermesPackage ];
  # Chat resets PYTHONPATH before launching the gateway via HERMES_PYTHON.
  postBuild = ''
    for program in hermes hermes-agent hermes-acp; do
      rm "$out/bin/$program"
      substitute ${hermesPackage}/bin/"$program" "$out/bin/$program" \
        --replace-fail "export HERMES_PYTHON='${stockPython}/bin/python3'" \
                       "export HERMES_PYTHON='${hermesVenv}/bin/python3'" \
        --replace-fail 'exec -a "$0"' 'exec "$HERMES_PYTHON"'
      chmod +x "$out/bin/$program"
    done
  '';
  passthru = {
    inherit (hermesPackage) version;
    inherit hermesVenv;
  };
}
