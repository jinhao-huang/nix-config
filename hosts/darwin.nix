{ sshKeys, sshHosts }:
let
  common = {
    system = "aarch64-darwin";
    username = "jinhaohuang";
    homeDirectory = "/Users/jinhaohuang";
    authorizedKeyFiles = [ sshKeys.personal ];
    hermes = {
      enable = false;
      gateway.enable = false;
    };
    pi = { };
  };
in
{
  laptop = common // {
    homebrew.casks = [
      "pixcake"
      "telegram"
      "tencent-meeting"
      "videofusion"
      "wechat"
    ];
  };
  desktop = common // {
    tailnetHost = sshHosts.mac-mini.settings.HostName;
    musicLibrary = {
      checkout = "${common.homeDirectory}/Codes/personal/metaweave";
      nasHost = "fn-evo2";
    };
    hermes = common.hermes // {
      enable = true;
      backend.mode = "dashboard";
    };
    homebrew.casks = [
      "airbuddy"
      "betterdisplay"
    ];
  };
}
