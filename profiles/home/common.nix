{ lib, pkgs, ... }:
let
  inherit (pkgs) pnpm;
in
{
  imports = [
    ../../modules/ai-agents
    ../../modules/bash
    ../../modules/cli-tools
    ../../modules/pi
    ../../modules/ssh
    ../../modules/tmux
    ../../modules/vim
    ../../modules/git
    ../../modules/gh
    ../../modules/starship
    ../../modules/zsh
    ../../modules/direnv
    ../../modules/nix
  ];

  home.sessionPath = [ "$HOME/.local/bin" ];
  home.packages = [
    pkgs.rustup
    pnpm
    pnpm.nodejs-slim
    pnpm.nodejs-slim.npm # Provides npx for bundled agent skills.
  ];
  programs.go.enable = true;
  programs.home-manager.enable = true;
  programs.pi-coding-agent.settings.npmCommand = [ (lib.getExe pnpm) ];
  programs.uv.enable = true;

  modules.ai-agents = {
    enable = true;
    repoRelativePath = "nix-config";
  };
  modules.cli-tools.enable = true;
  modules.pi.enable = true;
  modules.tmux.enable = true;
  modules.vim.enable = true;
  modules.zsh.enable = true;
  modules.direnv.enable = true;
  modules.nix.enable = true;
}
