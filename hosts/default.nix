{
  lib,
  local ? { },
}:
let
  sshKeys = import ./public-keys;
  sshHosts = import ./ssh.nix { inherit sshKeys; };
  inventories = {
    darwin = import ./darwin.nix { inherit sshKeys sshHosts; };
    linux = import ./linux.nix { inherit sshKeys sshHosts; };
  };
  hostNames = lib.concatMap builtins.attrNames (builtins.attrValues inventories);
  unknownHosts = lib.subtractLists hostNames (builtins.attrNames local);
  overrides =
    if !builtins.isAttrs local then
      throw "host-local must contain an attribute set keyed by host name."
    else if unknownHosts != [ ] then
      throw "Unknown hosts in host-local: ${lib.concatStringsSep ", " unknownHosts}"
    else
      lib.mapAttrs (
        name: host:
        if !builtins.isAttrs host then
          throw "host-local.${name} must be an attribute set containing only pi and hermes."
        else if lib.subtractLists [ "pi" "hermes" ] (builtins.attrNames host) != [ ] then
          throw "host-local.${name} may only override pi defaults and Hermes settings."
        else if !(builtins.isAttrs (host.pi or { }) && builtins.isAttrs (host.hermes or { })) then
          throw "host-local.${name}.pi and .hermes must be attribute sets."
        else
          host
      ) local;
  merged = lib.mapAttrs (
    _: inventory:
    lib.mapAttrs (
      name: host:
      host
      // {
        hermes = lib.recursiveUpdate (host.hermes or { }) (overrides.${name}.hermes or { });
        # Replace the model pair together; absent fields inherit.
        pi = (host.pi or { }) // (overrides.${name}.pi or { });
      }
    ) inventory
  ) inventories;
in
# Validate every override entry, including overrides for a different build target.
builtins.deepSeq overrides (merged // { ssh = sshHosts; })
