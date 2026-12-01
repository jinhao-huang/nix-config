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
      homeExtraSpecialArgs = host: {
        homeManagerUnstable = home-manager-unstable;
        hermesAgent = hermes-agent;
        ohMyTmux = oh-my-tmux;
        sshHosts = hosts.ssh;
        inherit host;
      };
      sharedHome =
        {
          config,
          host,
          lib,
          pkgs,
          ...
        }:
        let
          agentPackages = llm-agents.packages.${pkgs.stdenv.hostPlatform.system};
          hermes = config.services.hermes-agent;
        in
        {
          home.packages = [
            agentPackages.tuicr
            agentPackages.code-review-graph
          ];
          modules.pi.defaults = host.pi;
          programs.pi-coding-agent.package = agentPackages.pi;
          services.hermes-agent.package = lib.mkDefault (
            assert lib.assertMsg (hermes.extraDependencyGroups == [ ] && hermes.extraPythonPackages == [ ])
              "The cached Hermes package has fixed Python dependencies. Select a customizable services.hermes-agent.package to add dependencies.";
            import ./modules/hermes/package.nix {
              inherit pkgs;
              llmAgents = llm-agents;
            }
          );
        };
      mkDarwinConfiguration =
        host:
        let
          unstablePkgs = mkPkgs nixpkgs-unstable host.system;
        in
        nix-darwin.lib.darwinSystem {
          specialArgs = {
            inherit
              configurationRevision
              homebrewTaps
              host
              ;
          };
          modules = [
            {
              nix.settings = nixConfig;
              nixpkgs.config = nixpkgsConfig;
              modules.mas-apps.package = unstablePkgs.mas;
            }
            ./profiles/system/darwin
            nix-homebrew.darwinModules.nix-homebrew
            home-manager.darwinModules.home-manager
            {
              home-manager.useGlobalPkgs = true;
              home-manager.useUserPackages = true;
              home-manager.extraSpecialArgs = homeExtraSpecialArgs host;
              home-manager.users.${host.username} = {
                imports = [
                  ./profiles/home/darwin.nix
                  sharedHome
                ];
                home.packages = [ unstablePkgs.typst ];
                modules.proton-pass.package = unstablePkgs.proton-pass-cli;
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
        in
        {
          deploy = pkgs.callPackage ./packages/deploy { nix = pkgs.lixPackageSets.stable.lix; };
          hermes-secrets = pkgs.callPackage ./packages/hermes-secrets {
            linuxHosts = hosts.linux;
            protonPass = unstablePkgs.proton-pass-cli;
          };
          proton-pass-cli = unstablePkgs.proton-pass-cli;
        }
      );

      darwinConfigurations = nixpkgs.lib.mapAttrs (_: mkDarwinConfiguration) hosts.darwin;

      homeConfigurations = nixpkgs.lib.mapAttrs (
        _: host:
        home-manager.lib.homeManagerConfiguration {
          pkgs = mkPkgs nixpkgs host.system;
          extraSpecialArgs = homeExtraSpecialArgs host;
          modules = [
            ./profiles/home/linux.nix
            sharedHome
            {
              home.username = host.username;
              home.homeDirectory = host.homeDirectory;
              modules.ssh.authorizedKeyFiles = host.authorizedKeyFiles;
              modules.docker-ghcr = host.dockerGhcr or { };
              modules.deepseek-harness.package = llm-agents.packages.${host.system}.dsh;
              modules.sing-box = host.singBox;
            }
          ];
        }
      ) hosts.linux;

      checks = forAllSystems (
        system:
        let
          pkgs = mkPkgs nixpkgs system;
        in
        {
          ai-agent-skills = pkgs.callPackage ./modules/ai-agents/checks { };
          docker-credential-ghcr = pkgs.callPackage ./modules/docker-ghcr/tests.nix { };
          ensure-linger = pkgs.callPackage ./profiles/home/tests.nix { };
          hermes-runtime = pkgs.callPackage ./modules/hermes/tests.nix {
            hermesAgent = hermes-agent;
          };
          sing-box-runtime = pkgs.callPackage ./modules/sing-box/tests.nix { };
          ssh-authorized-keys = pkgs.callPackage ./modules/ssh/tests.nix { };
        }
        // nixpkgs.lib.mapAttrs' (
          name: _: nixpkgs.lib.nameValuePair "${name}-home" self.homeConfigurations.${name}.activationPackage
        ) (nixpkgs.lib.filterAttrs (_: host: host.system == system) hosts.linux)
      );
    };
}
