{
  lib,
  local ? { },
}:
let
  tailnetDomain = "bison-agama.ts.net";
  mkTailnetHost = name: "${name}.${tailnetDomain}";
  sshKeys = import ./public-keys;
  hostKeys = import ./host-keys;
  reverseTunnels = {
    iscas-r750xa = rec {
      targetHost = "iscas-r750xa";
      relayHost = "iscas-square";
      relayUser = "huangjh26";
      relayHomeDirectory = "/home/huangjh26";
      relayHostKeyAlias = "iscas-square";
      relayHostKeyFile = hostKeys.iscas-square;
      stateRelativePath = ".local/state/ssh-reverse-tunnel/iscas-r750xa";
      stateDir = "${relayHomeDirectory}/${stateRelativePath}";
      socketPath = "${stateDir}/current.sock";
      publicKeyFile = sshKeys.r750xa-tunnel;
      protonPassItem = "pass://Dev/SSH Reverse Tunnel iscas-r750xa";
    };
  };
  sshHosts = import ./ssh.nix {
    inherit
      hostKeys
      mkTailnetHost
      reverseTunnels
      sshKeys
      ;
  };
  inventories = {
    darwin = import ./darwin.nix { inherit mkTailnetHost sshKeys; };
    linux = import ./linux.nix {
      inherit
        mkTailnetHost
        reverseTunnels
        sshKeys
        ;
    };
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
builtins.deepSeq overrides (
  merged
  // {
    ssh = sshHosts;
    inherit reverseTunnels;
  }
)
