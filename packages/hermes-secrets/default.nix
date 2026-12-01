{
  lib,
  writeShellApplication,
  writeText,
  python3,
  protonPass,
  openssh,
  linuxHosts,
}:
let
  hermesConstants = import ../../modules/hermes/constants.nix;
  refsFor =
    host:
    hermesConstants.modelKeyReferences
    // lib.optionalAttrs (
      (host.hermes.backend.mode or "none") == "dashboard"
    ) hermesConstants.dashboardAuthReferences;
  targets =
    lib.mapAttrs
      (
        name: host:
        let
          refs = refsFor host;
        in
        {
          destination = "${host.username}@${name}";
          path = host.hermesCredentialFile;
          references = writeText "hermes-${name}.env.refs" (
            lib.concatLines (lib.mapAttrsToList (key: ref: "${key}=${ref}") refs)
          );
          keys = builtins.attrNames refs;
        }
      )
      (
        lib.filterAttrs (
          _: host: (host.hermes.enable or false) && host ? tailnetHost && host ? hermesCredentialFile
        ) linuxHosts
      );
  inventory = writeText "hermes-secret-targets.json" (builtins.toJSON targets);
in
writeShellApplication {
  name = "hermes-secrets";
  text = ''
    exec ${lib.getExe python3} ${./publish.py} ${inventory} \
      ${lib.getExe' protonPass "pass-cli"} ${lib.getExe' openssh "ssh"} "$@"
  '';
}
