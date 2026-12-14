{
  description = "Jinhao macOS and Linux environments";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    nix-darwin.url = "github:nix-darwin/nix-darwin/nix-darwin-26.05";
    nix-darwin.inputs.nixpkgs.follows = "nixpkgs";

    home-manager.url = "github:nix-community/home-manager/release-26.05";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";

    # Selectively backport the Pi module until it reaches a Home Manager release.
    home-manager-unstable = {
      url = "github:nix-community/home-manager/master";
      flake = false;
    };

    host-local = {
      url = "file:///dev/null";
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
        local = if builtins.readFile host-local == "" then { } else import host-local;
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
      binaryCaches = {
        extra-substituters = [ "https://cache.numtide.com?priority=50" ];
        extra-trusted-public-keys = [
          "niks3.numtide.com-1:DTx8wZduET09hRmMtKdQDxNNthLQETkc/yaX7M4qK0g="
        ];
      };
      mkPkgs =
        source: system:
        import source {
          inherit system;
          config = nixpkgsConfig;
        };
      unstablePkgsBySystem = forAllSystems (mkPkgs nixpkgs-unstable);
      configurationRevision = self.rev or self.dirtyRev or null;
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
          unstablePkgs = unstablePkgsBySystem.${pkgs.stdenv.hostPlatform.system};
          hermes = config.services.hermes-agent;
        in
        {
          home.packages = [
            agentPackages.code-review-graph
            agentPackages.minimax-code
            agentPackages.tuicr
            unstablePkgs.typst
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
          unstablePkgs = unstablePkgsBySystem.${host.system};
        in
        nix-darwin.lib.darwinSystem {
          specialArgs = {
            inherit
              configurationRevision
              host
              ;
          };
          modules = [
            {
              nix.settings = binaryCaches;
              nixpkgs.config = nixpkgsConfig;
              modules.mas-apps.package = unstablePkgs.mas;
            }
            ./profiles/system/darwin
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
          unstablePkgs = unstablePkgsBySystem.${system};
        in
        {
          deploy = pkgs.callPackage ./packages/deploy {
            nix = pkgs.lixPackageSets.stable.lix;
            nixOptions = binaryCaches;
          };
          host-secrets = pkgs.callPackage ./packages/host-secrets {
            linuxHosts = hosts.linux;
            reverseTunnels = hosts.reverseTunnels;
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
              nix.settings = binaryCaches;
              modules.ssh.authorizedKeys = nixpkgs.lib.mkIf (host ? authorizedKeyFiles) {
                enable = true;
                keyFiles = host.authorizedKeyFiles;
              };
              modules.ssh-reverse-tunnel = host.sshReverseTunnel or { };
              modules.docker-ghcr = host.dockerGhcr or { };
              modules.deepseek-harness = (host.deepseekHarness or { }) // {
                package = llm-agents.packages.${host.system}.dsh;
              };
              modules.sing-box = host.singBox or { };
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
          deploy-runtime = pkgs.callPackage ./packages/deploy/tests.nix { };
          docker-credential-ghcr = pkgs.callPackage ./modules/docker-ghcr/tests.nix { };
          ensure-linger = pkgs.callPackage ./profiles/home/tests.nix { };
          hermes-runtime = pkgs.callPackage ./modules/hermes/tests.nix {
            hermesAgent = hermes-agent;
          };
          host-secrets = pkgs.callPackage ./packages/host-secrets/tests.nix { };
          sing-box-runtime = pkgs.callPackage ./modules/sing-box/tests.nix { };
          spotlight-exclusions = pkgs.callPackage ./modules/spotlight/tests.nix { };
          ssh-authorized-keys = pkgs.callPackage ./modules/ssh/tests.nix { };
          ssh-reverse-tunnel = pkgs.callPackage ./modules/ssh-reverse-tunnel/tests.nix { };
        }
        // nixpkgs.lib.mapAttrs' (
          name: _: nixpkgs.lib.nameValuePair "${name}-home" self.homeConfigurations.${name}.activationPackage
        ) (nixpkgs.lib.filterAttrs (_: host: host.system == system) hosts.linux)
      );
    };
}
