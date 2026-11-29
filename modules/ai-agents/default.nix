{
  config,
  lib,
  options,
  pkgs,
  ...
}:
let
  cfg = config.modules.ai-agents;
  skillsDir = "${config.home.homeDirectory}/${cfg.repoRelativePath}/modules/ai-agents/skills";
  bundledSkills = lib.mapAttrs (name: _: config.lib.file.mkOutOfStoreSymlink "${skillsDir}/${name}") (
    lib.filterAttrs (_: type: type == "directory") (builtins.readDir ./skills)
  );
  skillSources =
    bundledSkills // lib.mapAttrs (_: config.lib.file.mkOutOfStoreSymlink) cfg.externalSkills;
  skills = pkgs.linkFarm "ai-agent-skills" (
    lib.mapAttrsToList (name: path: { inherit name path; }) skillSources
  );
  context = lib.concatStringsSep "\n\n" (
    [ (builtins.readFile ./global-guidelines.md) ]
    ++ lib.optional (cfg.environment != "") cfg.environment
  );
  codexContext = lib.concatStringsSep "\n\n" [
    context
    (builtins.readFile ./codex-guidelines.md)
  ];
in
{
  _class = "homeManager";

  options.modules.ai-agents = {
    enable = lib.mkEnableOption "AI agents configuration (guidance, skills, etc.)";

    repoRelativePath = lib.mkOption {
      type = lib.types.strMatching "[^/].*";
      description = "Path to the configuration repository relative to the home directory.";
    };

    environment = lib.mkOption {
      type = lib.types.lines;
      default = "";
      description = "Machine-specific execution guidance appended to the shared global instructions.";
    };

    externalSkills = lib.mkOption {
      type = lib.types.attrsOf (lib.types.strMatching "/.+");
      default = { };
      description = "External skill directories selected by the home profile, keyed by skill name.";
    };

    tuicr = {
      enable = lib.mkEnableOption "tuicr terminal diff review tool";

      package = lib.mkOption {
        type = lib.types.package;
        description = "tuicr package selected by the flake.";
      };
    };

    codeReviewGraph = {
      enable = lib.mkEnableOption "code-review-graph local knowledge graph CLI and MCP server";

      package = lib.mkOption {
        type = lib.types.package;
        description = "code-review-graph package selected by the flake.";
      };
    };
  };

  config = lib.mkIf cfg.enable {
    home.packages =
      lib.optional cfg.tuicr.enable cfg.tuicr.package
      ++ lib.optional cfg.codeReviewGraph.enable cfg.codeReviewGraph.package;
    assertions = [
      {
        assertion = lib.all (
          name: builtins.match "[a-z0-9]+(-[a-z0-9]+)*" name != null && builtins.stringLength name <= 64
        ) (builtins.attrNames cfg.externalSkills);
        message = "External AI skill names must use lowercase kebab-case and be at most 64 characters.";
      }
      {
        assertion = builtins.intersectAttrs bundledSkills cfg.externalSkills == { };
        message = "External AI skills must not replace bundled skills.";
      }
    ];

    programs = {
      claude-code.context = context;
      antigravity-cli.context.GEMINI = context;
      codex = {
        enable = true;
        # Codex is installed outside Home Manager; manage only its context.
        package = null;
        context = codexContext;
      };
    }
    // lib.optionalAttrs (options.programs ? pi-coding-agent) {
      pi-coding-agent.context = context;
    };

    # Home Manager has no native option for the shared .agents/skills directory.
    home.file.".agents/skills".source = skills;
    # DeepSeek Harness has no native Home Manager context option.
    home.file.".dsh/AGENTS.md".text = context;
  };
}
