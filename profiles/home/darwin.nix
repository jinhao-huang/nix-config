{
  config,
  lib,
  pkgs,
  sshHosts,
  ...
}:
let
  # Surge Enhanced Mode resolves proxied domains into this range.
  surgeFakeIpRanges = [ "198.18.0.0/15" ];
in
{
  imports = [
    ./common.nix
    ./hermes
    ./hermes/music-library.nix
    ../../modules/proton-pass
    ../../modules/deepseek-harness
    ../../modules/zed
    ../../modules/spotlight
    ../../modules/telegram-mcp
  ];

  home.stateVersion = "25.05";
  home.sessionPath = [ "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin" ];
  home.sessionVariables.T3CODE_TELEMETRY_ENABLED = "false";
  home.packages = [
    # Keep Ghostty's terminal definition available to incoming SSH sessions even
    # though the application itself is installed through Homebrew.
    pkgs.ghostty-bin.terminfo
    pkgs.lima
  ];

  programs.ghostty = {
    enable = true;
    package = null; # Ghostty is installed through Homebrew on macOS.
    # Disable the cursor feature: it wraps zle-keymap-select/line-finish for
    # cursor switching, conflicting with zsh-vi-mode and zsh-syntax-highlighting.
    enableZshIntegration = true;
    settings = {
      shell-integration = "detect";
      # Install Ghostty's terminfo on SSH hosts when possible and fall back to
      # xterm-256color when the remote host cannot install it.
      shell-integration-features = "no-cursor,ssh-env,ssh-terminfo";
    };
  };
  programs.gpg.enable = true;
  programs.t3code = {
    enable = true;
    package = null; # T3 Code is installed through Homebrew on macOS.
    mutableUserSettings = true;
    userSettings = {
      enableProviderUpdateChecks = false;
    };
  };

  modules.proton-pass.enable = true;
  modules.ssh.hosts = sshHosts;
  modules.ssh.agentSocket = config.modules.proton-pass.sshAgentSocket;
  modules.pi.webSearch.allowRanges = surgeFakeIpRanges;
  modules.deepseek-harness.enable = true;
  modules.spotlight = {
    enable = true;
    exclusions = [
      "${config.home.homeDirectory}/Codes"
      "${config.home.homeDirectory}/Library/pnpm"
      "${config.home.homeDirectory}/Library/Application Support/Antigravity"
      "${config.home.homeDirectory}/Library/Application Support/Zed"
      "${config.home.homeDirectory}/.codex/worktrees"
    ];
  };
  modules.telegram-mcp = {
    enable = true;
    writeTools = [
      "send_message"
      "press_inline_button"
      "download_media"
    ];
  };
  services.hermes-agent.settings = lib.mkBefore {
    agent.environment_hint = ''
      Respond in Chinese unless the user requests another language.
      Home Manager and nix-darwin manage this macOS environment.
      Network access is normally handled by Surge. Run commands normally;
      inspect the active takeover and routing state if access fails.
    '';
    security.fake_ip_ranges = surgeFakeIpRanges;
  };
  modules.ai-agents = {
    externalSkills.surge = "/Applications/Surge.app/Contents/Resources/Skills/surge";
    environment = ''
      ## Local Execution Environment

      - Network access on this Mac is normally handled by Surge. Run commands normally; inspect the active takeover and routing state if access fails.
      - For Surge operations or network diagnosis on this Mac, read `~/.agents/skills/surge/SKILL.md` and use `surge-cli`.

      ## Linux VM Validation

      - Lima (`limactl`) is available on this machine for Linux VM validation. Use the repository's VM/test workflow when provided.
      - Give ad hoc instances a project-specific prefix and pass their names explicitly. Operate only on instances owned by the current task; keep VM definitions and lifecycle rules in the owning repository.
    '';
  };
}
