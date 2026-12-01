{ host, ... }:
{
  services.openssh = {
    enable = true;
    extraConfig = ''
      PermitRootLogin no
      PubkeyAuthentication yes
      PasswordAuthentication no
      KbdInteractiveAuthentication no
      AllowUsers ${host.username}
      UsePAM yes
      # Use nix-darwin's AuthorizedKeysCommand instead of user-managed files.
      AuthorizedKeysFile none
    '';
  };

  users.users.${host.username}.openssh.authorizedKeys.keyFiles = host.authorizedKeyFiles;
}
