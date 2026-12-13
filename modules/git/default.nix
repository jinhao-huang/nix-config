{
  config,
  host,
  lib,
  ...
}:
let
  userName = "Jinhao Huang";
  userEmail = "me@jinhaohuang.com";
  allowedSigners = "git/allowed_signers";
  gitSigningKey = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFgb0OhbTZQuqxdcczlzlsEbOGUszYHfo+qI/lbQEUqR";
in
{
  _class = "homeManager";

  programs.git = {
    enable = true;
    ignores = [
      ".DS_Store"
      ".exec-plans/"
    ];

    signing = {
      key = "key::${gitSigningKey}";
      format = "ssh";
      signByDefault = true;
    };

    settings = {
      user = {
        name = userName;
        email = userEmail;
      };
      init.defaultBranch = "main";
      push.autoSetupRemote = true;
      fetch.prune = true;
      pull.ff = "only";
      gpg.ssh.allowedSignersFile = "${config.xdg.configHome}/${allowedSigners}";
    };

    includes = lib.optional (host ? flawsDir) {
      condition = "gitdir:${host.flawsDir}/";
      contents = {
        pull = {
          ff = true;
          rebase = true;
        };
        rebase.autoStash = true;
        core = {
          hooksPath = ".githooks";
          sharedRepository = "0600";
        };
      };
    };
  };

  xdg.configFile.${allowedSigners}.text = ''
    ${userEmail} ${gitSigningKey}
  '';
}
