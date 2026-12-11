{
  lib,
  stdenv,
  coreutils,
  git,
  nix,
  nixOptions ? { },
  python3,
  systemd ? null,
  writeShellApplication,
}:
let
  isLinux = stdenv.hostPlatform.isLinux;
  formatNixOptionValue =
    value:
    if builtins.isList value then
      lib.concatMapStringsSep " " formatNixOptionValue value
    else if builtins.isBool value then
      lib.boolToString value
    else
      toString value;
  nixOptionArgs = lib.concatLists (
    lib.mapAttrsToList (
      name: value:
      if value == null then
        [ ]
      else
        [
          "--option"
          name
          (formatNixOptionValue value)
        ]
    ) nixOptions
  );
in
assert lib.assertMsg (!isLinux || systemd != null) "packages/deploy requires systemd on Linux.";
writeShellApplication {
  name = "deploy";
  runtimeInputs = [
    coreutils
    git
    nix
    python3
  ]
  ++ lib.optionals isLinux [ systemd ];
  text = ''
    usage() {
      echo "Usage: nix run .#deploy -- {build|switch} HOST [COMMAND_OPTIONS...]"
      echo "Run in the repository as the regular user; Darwin switch invokes sudo."
    }

    if [[ ''${1-} == --help ]]; then
      usage
      exit 0
    fi
    if [[ $# -lt 2 ]]; then
      usage >&2
      exit 1
    fi

    action=$1
    host=$2
    shift 2
    case "$action" in
      build|switch) ;;
      *) usage >&2; exit 1 ;;
    esac
    if [[ ! $host =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]; then
      echo "Invalid host name: $host" >&2
      exit 1
    fi
    if [[ $EUID -eq 0 ]]; then
      echo "Run deploy as the regular user, without sudo." >&2
      exit 1
    fi

    case "$(uname -s)" in
      Darwin)
        configurations=darwinConfigurations
        build_attribute=system
        cli_attribute=config.system.build.darwin-rebuild
        ;;
      Linux)
        configurations=homeConfigurations
        build_attribute=activationPackage
        cli_attribute=config.programs.home-manager.package
        ;;
      *) echo "Only Darwin and Linux are supported." >&2; exit 1 ;;
    esac

    # The executable lives in the store; locate the writable checkout at runtime.
    if ! repo_root=$(git rev-parse --show-toplevel 2>/dev/null) ||
      [[ ! -f "$repo_root/flake.nix" || ! -f "$repo_root/hosts/default.nix" ]]; then
      echo "Run deploy from the nix-config repository." >&2
      exit 1
    fi

    nix_command=(nix --extra-experimental-features 'nix-command flakes')
    nix_option_flags=(${lib.escapeShellArgs nixOptionArgs})
    local_flags=()
    local_inventory="$repo_root/hosts/inventory.local.nix"
    if [[ -e $local_inventory || -L $local_inventory ]]; then
      if [[ ! -f $local_inventory || ! -r $local_inventory ]]; then
        echo "Local inventory must be a readable file: $local_inventory" >&2
        exit 1
      fi
      # Skip --override-input when the local inventory is empty to avoid lock warnings.
      has_overrides=$("''${nix_command[@]}" eval --file "$local_inventory" \
        --apply 'x: if builtins.isAttrs x then x != {} else throw "host-local must contain an attribute set keyed by host name."')
      if [[ $has_overrides == true ]]; then
        local_flags=(--no-write-lock-file --override-input host-local "path:$local_inventory")
      fi
    fi

    configuration="$repo_root#$configurations.$host"
    if [[ $action == build ]]; then
      exec "''${nix_command[@]}" build --no-link "''${nix_option_flags[@]}" "$@" "''${local_flags[@]}" \
        "$configuration.$build_attribute"
    fi

    # Resolve the CLI from the selected configuration, including on a fresh machine.
    cli=$("''${nix_command[@]}" build --no-link --print-out-paths \
      "''${local_flags[@]}" "$configuration.$cli_attribute")
    if [[ $configurations == darwinConfigurations ]]; then
      exec sudo -H "$cli/bin/darwin-rebuild" switch "''${nix_option_flags[@]}" "$@" \
        --flake "$repo_root#$host" "''${local_flags[@]}"
    else
      local_flags_json=$(python3 -c 'import json, sys; print(json.dumps(sys.argv[1:]))' "''${local_flags[@]}")
      exec ${lib.getExe python3} ${./switch-linux.py} \
        --repo-root "$repo_root" \
        --host "$host" \
        --cli "$cli" \
        --nix ${lib.escapeShellArg (lib.getExe nix)} \
        --systemctl ${
          lib.escapeShellArg (if isLinux then lib.getExe' systemd "systemctl" else "systemctl")
        } \
        --systemd-run ${
          lib.escapeShellArg (if isLinux then lib.getExe' systemd "systemd-run" else "systemd-run")
        } \
        --build-attr "$configuration.$build_attribute" \
        --local-flags-json "$local_flags_json" \
        --nix-options-json ${lib.escapeShellArg (builtins.toJSON nixOptionArgs)} \
        -- "$@"
    fi
  '';
  meta = {
    description = "Build and activate host environments with local inventory overrides";
    mainProgram = "deploy";
    platforms = lib.platforms.darwin ++ lib.platforms.linux;
  };
}
