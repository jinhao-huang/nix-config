{ ... }:
{
  _class = "homeManager";

  programs.starship = {
    enable = true;
    enableZshIntegration = true;

    # Refresh after Starship upgrades:
    # starship preset plain-text-symbols > modules/starship/plain-text-symbols.toml
    settings = (builtins.fromTOML (builtins.readFile ./plain-text-symbols.toml)) // {
      add_newline = false;
      command_timeout = 1000;
    };
  };
}
