rec {
  description = "Jinhao macOS and Linux environments";

  nixConfig = {
    extra-substituters = [ "https://cache.numtide.com?priority=50" ];
    extra-trusted-public-keys = [
      "niks3.numtide.com-1:DTx8wZduET09hRmMtKdQDxNNthLQETkc/yaX7M4qK0g="
    ];
  };

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    nix-darwin.url = "github:nix-darwin/nix-darwin/nix-darwin-26.05";
    nix-darwin.inputs.nixpkgs.follows = "nixpkgs";

    nix-homebrew.url = "github:zhaofengli/nix-homebrew";
    # Optional: Declarative tap management
    homebrew-core = {
      url = "github:homebrew/homebrew-core";
      flake = false;
    };
    homebrew-cask = {
      url = "github:homebrew/homebrew-cask";
      flake = false;
    };
    homebrew-steipete = {
      url = "github:steipete/homebrew-tap";
      flake = false;
    };
    homebrew-jinhao-huang = {
      url = "github:jinhao-huang/homebrew-tap";
      flake = false;
    };
    home-manager.url = "github:nix-community/home-manager/release-26.05";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";

    # Selectively backport the Pi module until it reaches a Home Manager release.
    home-manager-unstable = {
      url = "github:nix-community/home-manager/master";
      flake = false;
    };

    host-local = {
      url = "path:./hosts/empty-local.nix";
      flake = false;
    };

    llm-agents.url = "github:numtide/llm-agents.nix";
    hermes-agent.url = "github:NousResearch/hermes-agent";

    oh-my-tmux = {
      url = "github:gpakosz/.tmux";
      flake = false;
    };
  };

  outputs =
    {
      self,
      nix-darwin,
      nixpkgs,
      nixpkgs-unstable,
      nix-homebrew,
      homebrew-core,
      homebrew-cask,
      homebrew-steipete,
      homebrew-jinhao-huang,
      home-manager,
      home-manager-unstable,
      host-local,
      llm-agents,
      hermes-agent,
      oh-my-tmux,
      ...
    }:
    let
      hosts = import ./hosts {
        lib = nixpkgs.lib;
        local = import host-local;
      };
      supportedSystems = [
        "aarch64-darwin"
        "aarch64-linux"
        "x86_64-linux"
      ];
      forAllSystems = nixpkgs.lib.genAttrs supportedSystems;
      nixpkgsConfig = {
        allowUnfree = true;
      };
      mkPkgs =
        source: system:
        import source {
          inherit system;
          config = nixpkgsConfig;
        };
      configurationRevision = self.rev or self.dirtyRev or null;
      homebrewTaps = {
        "homebrew/homebrew-core" = homebrew-core;
        "homebrew/homebrew-cask" = homebrew-cask;
        "steipete/homebrew-tap" = homebrew-steipete;
        "jinhao-huang/homebrew-tap" = homebrew-jinhao-huang;
      };
      cachedHermes =
        {
          config,
          lib,
          pkgs,
          ...
        }:
        let
          system = pkgs.stdenv.hostPlatform.system;
          hermes = config.services.hermes-agent;
          hermesPackage = llm-agents.packages.${system}.hermes-agent;
          hermesPython = llm-agents.inputs.nixpkgs.legacyPackages.${system}.python3;
          stockPython = hermesPython.withPackages (_: hermesPackage.dependencies);
          hermesVenv = stockPython.override (args: {
            extraLibs = args.extraLibs ++ [ hermesPython.pkgs.packaging ];
            postBuild = ''
              printf '%s\n' ${hermesPackage}/${hermesPython.sitePackages} > "$out/${hermesPython.sitePackages}/hermes.pth"
            '';
          });
        in
        {
          services.hermes-agent.package = lib.mkDefault (
            assert lib.assertMsg (hermes.extraDependencyGroups == [ ] && hermes.extraPythonPackages == [ ])
              "The cached Hermes package has fixed Python dependencies. Remove extraDependencyGroups and extraPythonPackages or select a cached package with the required dependencies.";
            pkgs.symlinkJoin {
              inherit (hermesPackage) name meta;
              paths = [ hermesPackage ];
              # Chat resets PYTHONPATH before launching the gateway via HERMES_PYTHON.
              postBuild = ''
                for program in hermes hermes-agent hermes-acp; do
                  rm "$out/bin/$program"
                  substitute ${hermesPackage}/bin/"$program" "$out/bin/$program" \
                    --replace-fail "export HERMES_PYTHON='${stockPython}/bin/python3'" \
                                   "export HERMES_PYTHON='${hermesVenv}/bin/python3'" \
                    --replace-fail 'exec -a "$0"' 'exec "$HERMES_PYTHON"'
                  chmod +x "$out/bin/$program"
                done
              '';
              passthru = {
                inherit (hermesPackage) version;
                inherit hermesVenv;
              };
            }
          );
        };
      mkDarwinConfiguration =
        darwinHost:
        nix-darwin.lib.darwinSystem {
          specialArgs = {
            inherit
              configurationRevision
              darwinHost
              homebrewTaps
              ;
            masPackage = (mkPkgs nixpkgs-unstable darwinHost.system).mas;
          };
          modules = [
            {
              nix.settings = nixConfig;
              nixpkgs.config = nixpkgsConfig;
              modules.tailscale.package = self.packages.${darwinHost.system}.tailscale;
            }
            ./profiles/system/darwin
            nix-homebrew.darwinModules.nix-homebrew
            home-manager.darwinModules.home-manager
            {
              home-manager.useGlobalPkgs = true;
              home-manager.useUserPackages = true;
              home-manager.users.${darwinHost.username} =
                {
                  pkgs,
                  ...
                }:
                let
                  system = pkgs.stdenv.hostPlatform.system;
                  selectedPackages = self.packages.${system};
                  agentPackages = llm-agents.packages.${system};
                in
                {
                  imports = [
                    (import ./profiles/home/darwin.nix { inherit darwinHost; })
                    cachedHermes
                  ];

                  modules.ai-agents.tuicr.package = agentPackages.tuicr;
                  modules.ai-agents.codeReviewGraph.package = agentPackages.code-review-graph;
                  modules.proton-pass.package = selectedPackages.proton-pass-cli;
                  modules.typst.package = selectedPackages.typst;
                  modules.pi.defaults = darwinHost.pi;
                  modules.hermes.protonPassReferences = darwinHost.hermesProtonPass or { };
                  services.hermes-agent = darwinHost.hermes;
                  programs = {
                    claude-code.package = agentPackages.claude-code;
                    antigravity-cli.package = agentPackages.antigravity-cli;
                    pi-coding-agent.package = agentPackages.pi;
                  };
                };

              home-manager.extraSpecialArgs = {
                homeManagerUnstable = home-manager-unstable;
                hermesAgent = hermes-agent;
                ohMyTmux = oh-my-tmux;
              };
            }
          ];
        };
    in
    {
      packages = forAllSystems (
        system:
        let
          pkgs = mkPkgs nixpkgs system;
          unstablePkgs = mkPkgs nixpkgs-unstable system;
          configurationReference = pkgs.callPackage ./packages/configuration-reference {
            inherit home-manager;
          };
        in
        {
          deploy = pkgs.callPackage ./packages/deploy { nix = pkgs.lixPackageSets.stable.lix; };
          hermes-secrets = pkgs.callPackage ./packages/hermes-secrets {
            linuxHosts = hosts.linux;
            protonPass = self.packages.${system}.proton-pass-cli;
          };
          proton-pass-cli = unstablePkgs.proton-pass-cli;
          tailscale = unstablePkgs.tailscale;
          typst = unstablePkgs.typst;
          configuration-reference = configurationReference;
          update-configuration-reference = configurationReference.update;
        }
      );

      # Build Darwin profiles using:
      # $ darwin-rebuild build --flake .#laptop
      # $ darwin-rebuild build --flake .#desktop
      darwinConfigurations = nixpkgs.lib.mapAttrs (_: mkDarwinConfiguration) hosts.darwin;

      homeConfigurations = nixpkgs.lib.mapAttrs (
        _: host:
        home-manager.lib.homeManagerConfiguration {
          pkgs = mkPkgs nixpkgs host.system;
          extraSpecialArgs = {
            homeManagerUnstable = home-manager-unstable;
            hermesAgent = hermes-agent;
            linuxHost = host;
            ohMyTmux = oh-my-tmux;
          };
          modules = [
            ./profiles/home/linux.nix
            cachedHermes
            {
              home.username = host.username;
              home.homeDirectory = host.homeDirectory;
              modules.ssh.authorizedKeyFiles = host.authorizedKeyFiles;
              modules.pi.defaults = host.pi;
              services.hermes-agent = host.hermes;
              modules.docker-ghcr = host.dockerGhcr or { };
              modules.ai-agents.tuicr.package = llm-agents.packages.${host.system}.tuicr;
              modules.ai-agents.codeReviewGraph.package = llm-agents.packages.${host.system}.code-review-graph;
              modules.tailscale.package = self.packages.${host.system}.tailscale;
              programs.pi-coding-agent.package = llm-agents.packages.${host.system}.pi;
              modules.deepseek-harness.package = llm-agents.packages.${host.system}.dsh;
              modules.sing-box = host.singBox;
            }
          ];
        }
      ) hosts.linux;

      checks = forAllSystems (
        system:
        {
          configuration-reference = self.packages.${system}.configuration-reference.tests.up-to-date;
          docker-credential-ghcr =
            (mkPkgs nixpkgs system).callPackage ./packages/docker-credential-ghcr/tests.nix
              { };
          ai-agent-skills = (mkPkgs nixpkgs system).callPackage ./modules/ai-agents/checks { };
          hermes-runtime = (mkPkgs nixpkgs system).callPackage ./modules/hermes/tests.nix {
            hermesAgent = hermes-agent;
          };
          ssh-authorized-keys = (mkPkgs nixpkgs system).callPackage ./modules/ssh/tests.nix { };
        }
        // nixpkgs.lib.mapAttrs' (
          name: _: nixpkgs.lib.nameValuePair "${name}-home" self.homeConfigurations.${name}.activationPackage
        ) (nixpkgs.lib.filterAttrs (_: host: host.system == system) hosts.linux)
      );
    };
}
