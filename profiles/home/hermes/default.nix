{
  config,
  host,
  lib,
  pkgs,
  ...
}:
let
  constants = import ../../../modules/hermes/constants.nix;
  hermes = config.services.hermes-agent;
  managed = host ? tailnetHost && hermes.enable;
  dashboard = managed && hermes.backend.mode == "dashboard";
  dashboardUrl = "https://${host.tailnetHost}:${toString constants.dashboardHttpsPort}";
  environmentFiles = host.hermes.environmentFiles or [ ];
in
{
  imports = [ ../../../modules/hermes ];

  services.hermes-agent = lib.mkMerge [
    (builtins.removeAttrs host.hermes [ "environmentFiles" ])
    {
      # Reserve the upstream port for HTTPS on the userspace Tailscale node.
      backend.port = lib.mkDefault constants.dashboardBackendPort;
      workingDirectory = lib.mkDefault "${config.home.homeDirectory}/hermes-workspace";
      environmentFiles =
        if managed && host ? hermesCredentialFile then
          [ host.hermesCredentialFile ] ++ lib.remove host.hermesCredentialFile environmentFiles
        else
          environmentFiles;
      settings = lib.mkMerge [
        (lib.mkBefore {
          updates.check = false;
          auth.adopt_external_logins = false;
          security.allow_lazy_installs = false;
          agent.coding_context = "off";
          agent.reasoning_overrides.deepseek-flash = "high";
          terminal.backend = "local";
          model = {
            provider = "minimax-cn";
            default = "MiniMax-M3.1-Flash";
          };
          providers.minimax-cn.models."MiniMax-M3.1-Flash".supports_vision = true;
          skills.external_dirs = [
            (pkgs.linkFarm "hermes-skills" [
              {
                name = "research";
                path = ../../../modules/ai-agents/skills/research;
              }
              {
                name = "humanizer-zh";
                path = ../../../modules/ai-agents/skills/humanizer-zh;
              }
            ])
          ];
        })
        (lib.mkIf dashboard { dashboard.public_url = dashboardUrl; })
      ];
    }
  ];

  modules.hermes = lib.mkIf (pkgs.stdenv.hostPlatform.isDarwin && managed) {
    protonPassPackage = config.modules.proton-pass.package;
    protonPassReferences =
      constants.modelKeyReferences // lib.optionalAttrs dashboard constants.dashboardAuthReferences;
  };
}
