{
  host,
  ...
}:

{
  imports = [
    ./mas-apps
  ];

  modules.mas-apps = {
    apps = {
      "Amphetamine" = {
        id = 937984704;
        bundleIdentifier = "com.if.Amphetamine";
      };
      "Bob" = {
        id = 1630034110;
        bundleIdentifier = "com.hezongyidev.Bob";
      };
      "Canary Mail" = {
        id = 1236045954;
        bundleIdentifier = "io.canarymail.mac";
      };
      "Immersive Translate" = {
        id = 6447957425;
        bundleIdentifier = "com.immersivetranslate.Immersive-Translate";
      };
      "Keynote" = {
        id = 361285480;
        bundleIdentifier = "com.apple.Keynote";
      };
      "Numbers" = {
        id = 361304891;
        bundleIdentifier = "com.apple.Numbers";
      };
      "Pages" = {
        id = 361309726;
        bundleIdentifier = "com.apple.Pages";
      };
      "PastePal" = {
        id = 1503446680;
        bundleIdentifier = "com.onmyway133.PastePal";
      };
      "Proton Pass for Safari" = {
        id = 6502835663;
        bundleIdentifier = "me.proton.pass.catalyst";
      };
      "Seek for Safari" = {
        id = 6823153864;
        bundleIdentifier = "trim.seek.extension";
      };
      "TestFlight" = {
        id = 899247664;
        bundleIdentifier = "com.apple.TestFlight";
      };
      "Xcode" = {
        id = 497799835;
        bundleIdentifier = "com.apple.dt.Xcode";
      };
    };
  };

  homebrew = {
    enable = true;
    enableBashIntegration = true;
    enableZshIntegration = true;
    taps = [
      "jinhao-huang/tap"
      "steipete/tap"
    ];
    onActivation = {
      cleanup = "check";
      upgrade = false;
      autoUpdate = false;
    };

    casks = [
      "adobe-creative-cloud"
      "antigravity"
      "proton-pass"
      "app-cleaner"
      "cleanshot"
      "chatgpt"
      "steipete/tap/codexbar"
      "coteditor"
      "deepseek-harness"
      "drawio"
      "ghostty"
      "google-chrome"
      "keka"
      "kid3"
      "libreoffice"
      "jinhao-huang/tap/microsoft-office-slim"
      "obsidian"
      "omnigraffle"
      "orbstack"
      "proton-mail"
      "raycast"
      "rustdesk"
      "surge"
      "t3-code"
      "tableplus"
      "tower"
      "typora"
      "uuremote"
      "visual-studio-code"
      "zcode"
      "zed"
      "zotero"
    ]
    ++ host.homebrew.casks;
  };
}
