{
  config,
  host,
  lib,
  pkgs,
  ...
}:
let
  hermesConstants = import ../../modules/hermes/constants.nix;
  hasTailnet = host ? tailnetHost;
  deepseekHarness = config.modules.deepseek-harness;
  serveDeepseekHarness = hasTailnet && deepseekHarness.enable && deepseekHarness.service.enable;
  hermes = config.services.hermes-agent;
  serveHermes = hasTailnet && hermes.enable && hermes.backend.mode == "dashboard";
  hermesHttpsPort = hermesConstants.dashboardHttpsPort;
  hermesUrl = "https://${host.tailnetHost}:${toString hermesHttpsPort}";
  hermesTarget = "http://127.0.0.1:${toString hermes.backend.port}";
  langfuse = host.langfuse or { };
  serveLangfuse = hasTailnet && (langfuse.enable or false);
  langfuseHttpsPort = langfuse.httpsPort or 3000;
  langfuseBackendPort = langfuse.backendPort or 13000;
  langfuseTarget = "http://127.0.0.1:${toString langfuseBackendPort}";
  langfuseServeGuard = pkgs.writeShellApplication {
    name = "serve-healthy-langfuse";
    text = ''
      if ! ${lib.getExe pkgs.curl} --fail --silent --max-time 3 --noproxy '*' \
          ${lib.escapeShellArg "${langfuseTarget}/api/public/health"} \
          | ${lib.getExe pkgs.jq} -e '.status == "OK"' >/dev/null; then
        echo "Tailscale Serve is waiting for Langfuse on ${langfuseTarget}." >&2
        exit 1
      fi
      exec "$@"
    '';
  };
  ensureLinger = pkgs.writeShellApplication {
    name = "ensure-user-linger";
    runtimeInputs = [
      pkgs.coreutils
      pkgs.systemd
    ];
    text = builtins.readFile ./ensure-linger.sh;
  };
  # Minimal Linux hosts may omit /etc/fonts; provide a root fonts.conf whose
  # conf.d (50-user.conf) loads Home Manager's XDG fontconfig entries. Link it
  # at a stable XDG path so lingering sessions survive nix-collect-garbage.
  fontconfigFile = pkgs.makeFontsConf {
    fontDirectories = [ ];
    includes = [ "${pkgs.fontconfig.out}/etc/fonts/conf.d" ];
  };
  fontconfigRoot = "${config.xdg.configHome}/fontconfig/root.conf";
  servicePorts =
    lib.optional config.modules.sing-box.enable config.modules.sing-box.listenPort
    ++ lib.optionals (deepseekHarness.enable && deepseekHarness.service.enable) [
      deepseekHarness.service.port
      deepseekHarness.service.proxyPort
    ]
    ++ lib.optional (hermes.enable && hermes.backend.mode != "none") hermes.backend.port
    ++ lib.optional serveLangfuse langfuseBackendPort
    ++ lib.optionals config.modules.tailscale.enable (
      map (entry: entry.httpsPort) (lib.attrValues config.modules.tailscale.serve)
    );
in
{
  imports = [
    ./common.nix
    ./hermes
    ../../modules/docker-ghcr
    ../../modules/deepseek-harness
    ../../modules/sing-box
    ../../modules/ssh-reverse-tunnel
    ../../modules/tailscale/home-manager.nix
  ];

  home.stateVersion = "26.05";
  xdg.configFile."fontconfig/root.conf".source = fontconfigFile;
  home.sessionVariables = {
    FONTCONFIG_FILE = "\${FONTCONFIG_FILE:-${fontconfigRoot}}";
    XDG_RUNTIME_DIR = "\${XDG_RUNTIME_DIR:-/run/user/$(${lib.getExe' pkgs.coreutils "id"} -u)}";
  };
  systemd.user.sessionVariables = {
    FONTCONFIG_FILE = "\${FONTCONFIG_FILE:-${fontconfigRoot}}";
  }
  // lib.optionalAttrs (host ? flawsDir) {
    FLAWS_DIR = host.flawsDir;
  }
  // lib.optionalAttrs (host ? goToolchainDir) {
    GO_TOOLCHAIN_DIR = host.goToolchainDir;
  };

  fonts.fontconfig = {
    enable = true;
    defaultFonts = {
      sansSerif = [ "Source Han Sans SC" ];
      serif = [ "Source Han Serif SC" ];
      monospace = [
        "JetBrains Mono"
        "Source Han Sans SC"
      ];
    };
  };

  programs.bash = {
    enable = true;
    historyControl = [
      "ignoredups"
      "ignorespace"
    ];
    # Bash also reads .bashrc for non-interactive SSH commands, before its guard.
    bashrcExtra = ''
      . "${config.home.sessionVariablesPackage}/etc/profile.d/hm-session-vars.sh"
    '';
  };

  services.hermes-agent.settings = lib.mkBefore {
    agent.environment_hint = ''
      Respond in Chinese unless the user requests another language.
      Home Manager manages this Linux user environment. Use systemctl --user
      for user services; the host OS and Nix daemon are administrator-owned.
    ''
    + lib.optionalString config.modules.sing-box.enable ''
      For external HTTP/SOCKS access, run commands that support proxy environment
      variables through with-proxy COMMAND [ARGUMENT ...], for example:
      with-proxy curl -I https://github.com
      Run local-only commands normally. The wrapper requires the sing-box user
      service; if unavailable, inspect systemctl --user status sing-box and
      journalctl --user -u sing-box -n 50 --no-pager before retrying.
      SSH transports and tools that ignore proxy variables need their own routing.
      Keep proxy credentials and subscription data out of messages and logs.
    '';
  };

  modules.hermes.systemdProxy = lib.mkIf config.modules.sing-box.enable {
    enable = true;
    wrapper = "${config.home.path}/bin/with-proxy";
    unit = "sing-box.service";
    afterActivation = [ "applySingBox" ];
  };

  modules.deepseek-harness.service.publicHost = lib.mkIf hasTailnet (lib.mkDefault host.tailnetHost);

  modules.ai-agents.environment = ''
    ## Local Execution Environment

    - Home Manager manages this Linux user environment. The host operating system and Nix daemon remain administrator-owned; use `systemctl --user` for managed user services.
  ''
  + lib.optionalString config.modules.sing-box.enable ''

    ### Network Access

    - For external HTTP/SOCKS access, run commands that support proxy environment variables through `with-proxy COMMAND [ARGUMENT ...]`, for example `with-proxy curl -I https://github.com`. Local-only commands can run normally.
    - The wrapper checks the managed sing-box user service and injects its credentials and bypass list into the child environment. It does not start the service; SSH transports, independent daemons, and tools that ignore proxy environment variables need their own network configuration.
    - If the wrapper reports the proxy unavailable, inspect `systemctl --user status sing-box` and `journalctl --user -u sing-box -n 50 --no-pager` before retrying. Keep credentials and subscription data out of prompts and logs.
  '';

  modules.tailscale = lib.mkIf hasTailnet {
    enable = true;
    hostname = builtins.head (lib.splitString "." host.tailnetHost);
    incoming.enable = true;
    outboundProxy.enable = false;
    ssh.enable = false;
    serve = {
      deepseek-harness = lib.mkIf serveDeepseekHarness {
        httpsPort = deepseekHarness.service.publicPort;
        target = "http://127.0.0.1:${toString deepseekHarness.service.proxyPort}";
        systemdUnits = [ "deepseek-harness-proxy.service" ];
      };
      hermes = lib.mkIf serveHermes {
        httpsPort = hermesHttpsPort;
        target = hermesTarget;
        systemdUnits = [ "hermes-backend.service" ];
        guard = import ../../modules/hermes/serve-guard.nix {
          inherit lib pkgs;
          url = hermesUrl;
          target = hermesTarget;
        };
      };
      langfuse = lib.mkIf serveLangfuse {
        httpsPort = langfuseHttpsPort;
        target = langfuseTarget;
        guard = langfuseServeGuard;
      };
    };
  };

  assertions = [
    {
      assertion = lib.length (lib.unique servicePorts) == lib.length servicePorts;
      message = "Linux service ports must be distinct, including the tailnet HTTPS ports.";
    }
  ]
  ++ lib.optional serveHermes {
    assertion = hermes.backend.host == "127.0.0.1" && hermes.settings.dashboard.public_url == hermesUrl;
    message = "Hermes Serve requires a loopback bind and the configured tailnet URL.";
  };

  home.activation.ensureUserLinger = lib.mkIf (config.systemd.user.services != { }) (
    lib.hm.dag.entryBetween [ "prepareSingBox" "linkGeneration" "installPackages" ] [ "writeBoundary" ]
      ''
        run ${lib.getExe ensureLinger}
      ''
  );

  home.activation.ensureFlawsDirPerms = lib.mkIf (host ? flawsDir) (
    # Git does not preserve 0700 directory permissions on shared Linux hosts.
    lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      if [ -d ${lib.escapeShellArg host.flawsDir} ] && [ ! -L ${lib.escapeShellArg host.flawsDir} ]; then
        run ${lib.getExe' pkgs.coreutils "chmod"} 700 ${lib.escapeShellArg host.flawsDir}
      fi
    ''
  );

  xdg.enable = true;
  targets.genericLinux = {
    enable = true;
    # GPU integration requires host setup; keep the CLI profile unprivileged.
    gpu.enable = false;
  };

  # Select activation and shell integration tools; the host owns the daemon.
  nix.package = pkgs.lixPackageSets.stable.lix;
  nix.settings.extra-experimental-features = [
    "nix-command"
    "flakes"
  ];

  home.packages = [
    pkgs.fontconfig
    pkgs.ncurses
  ];
  home.sessionSearchVariables.TERMINFO_DIRS = [
    "${config.home.profileDirectory}/share/terminfo"
    "/etc/terminfo"
    "/lib/terminfo"
    "/usr/share/terminfo"
  ];
}
