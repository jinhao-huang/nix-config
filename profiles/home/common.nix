{
  host,
  lib,
  pkgs,
  ...
}:
let
  inherit (pkgs) pnpm;
in
{
  imports = [
    ../../modules/ai-agents
    ../../modules/pi
    ../../modules/ssh
    ../../modules/tmux
    ../../modules/git
    ../../modules/starship
    ../../modules/zsh
  ];

  home.sessionPath = [ "$HOME/.local/bin" ];
  home.sessionVariables =
    lib.optionalAttrs (host ? flawsDir) {
      FLAWS_DIR = host.flawsDir;
    }
    // lib.optionalAttrs (host ? goToolchainDir) {
      GO_TOOLCHAIN_DIR = host.goToolchainDir;
    };
  home.packages = [
    pkgs.curl
    pkgs.file
    pkgs.htop
    pkgs.jetbrains-mono
    pkgs.jq
    pkgs.lsof
    pkgs.ncdu
    pkgs.nixd
    pkgs.nixfmt
    pkgs.openssh
    pnpm
    pnpm.nodejs-slim
    pkgs.rsync
    pkgs.rustup
    pkgs.source-han-sans
    pkgs.source-han-serif
    pkgs.unzip
  ];

  programs = {
    bat.enable = true;
    direnv = {
      enable = true;
      enableZshIntegration = true;
      nix-direnv = {
        enable = true;
        package = pkgs.lixPackageSets.stable.nix-direnv;
      };
    };
    fd.enable = true;
    fzf.enable = true;
    gh = {
      enable = true;
      settings.git_protocol = "ssh";
      # Git remotes use SSH; credentials are managed separately.
      gitCredentialHelper.enable = false;
    };
    go.enable = true;
    home-manager.enable = true;
    mise.enable = true;
    pi-coding-agent.settings.npmCommand = [ (lib.getExe pnpm) ];
    ripgrep.enable = true;
    uv.enable = true;
    vim = {
      enable = true;
      defaultEditor = true;
      # Use Vim's built-in defaults without Home Manager's vim-sensible dependency.
      plugins = lib.mkForce [ ];
      extraConfig = "source $VIMRUNTIME/defaults.vim";
    };
    zoxide.enable = true;
  };

  modules.ai-agents.enable = true;
  modules.pi.enable = true;
}
