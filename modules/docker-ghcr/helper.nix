{
  lib,
  coreutils,
  jq,
  writeShellApplication,
  githubUser,
  tokenFile,
}:
writeShellApplication {
  name = "docker-credential-ghcr";
  runtimeInputs = [
    coreutils
    jq
  ];
  text = ''
    github_user=${lib.escapeShellArg githubUser}
    token_file=${lib.escapeShellArg tokenFile}

    if [[ $# -ne 1 ]]; then
      echo "Usage: docker-credential-ghcr {get|list|store|erase}" >&2
      exit 1
    fi

    read_token() {
      local mode raw
      if [[ ! -f $token_file || -L $token_file ]]; then
        return 1
      fi
      mode=$(stat -c '%a' -- "$token_file" 2>/dev/null) || return 1
      if (( (8#$mode & 077) != 0 )); then
        return 2
      fi
      raw=$(cat -- "$token_file" 2>/dev/null) || return 1
      raw=''${raw%$'\r'}
      if [[ -z $raw || $raw == *$'\n'* || $raw == *$'\r'* ]]; then
        return 3
      fi
      printf '%s' "$raw"
    }

    case "$1" in
      get|list)
        if [[ $1 == get ]]; then
          server=$(cat)
          if [[ $server != ghcr.io ]]; then
            echo "credentials not found in native keychain"
            exit 1
          fi
        fi
        rc=0
        token=$(read_token) || rc=$?
        if [[ $rc -ne 0 || -z $token ]]; then
          if [[ $1 == list ]]; then
            echo '{}'
            exit 0
          fi
          case "$rc" in
            2)
              echo "GHCR token file $token_file must not be readable by group or others (expected mode 0600)."
              ;;
            3)
              echo "GHCR token file $token_file must contain a single non-empty token line."
              ;;
            *)
              echo "No GHCR token at $token_file. Publish it from macOS with: nix run .#host-secrets -- <host> --only ghcr"
              ;;
          esac
          exit 1
        fi
        if [[ $1 == list ]]; then
          jq -n --arg username "$github_user" '{"ghcr.io": $username}'
        else
          # Keep the token out of process arguments.
          printf '%s' "$token" | jq -Rs --arg username "$github_user" \
            '{Username: $username, Secret: .}'
        fi
        ;;
      store|erase)
        cat >/dev/null
        echo "Credentials are managed by host-secrets. Rotate the token in Proton Pass and run: nix run .#host-secrets -- <host> --only ghcr"
        exit 1
        ;;
      *)
        echo "Unsupported credential helper action: $1" >&2
        exit 1
        ;;
    esac
  '';
  meta = {
    description = "Docker credential helper reading a private host-secrets token file for GHCR";
    mainProgram = "docker-credential-ghcr";
    platforms = lib.platforms.darwin ++ lib.platforms.linux;
  };
}
