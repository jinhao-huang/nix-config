"""Publish Linux host secrets from Proton Pass over SSH."""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


PLAIN_HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
RECEIVE = """
set -eu
umask 077
while IFS=' ' read -r path_b64 data_b64; do
  [ -n "$path_b64" ] || continue
  target=$(printf '%s' "$path_b64" | base64 -d)
  directory=${target%/*}
  mkdir -p -- "$directory"
  chmod 700 -- "$directory"
  temporary=$(mktemp -- "$directory/.host-secret.XXXXXXXX")
  trap 'rm -f -- "$temporary"' EXIT
  printf '%s' "$data_b64" | base64 -d > "$temporary"
  chmod 600 -- "$temporary"
  mv -fT -- "$temporary" "$target"
  trap - EXIT
done
"""


def fetch_reference(proton_pass: str, reference: str) -> str:
    result = subprocess.run(
        [proton_pass, "item", "view", reference],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def validate_single_line(key: str, raw: str) -> str:
    value = raw.rstrip("\r\n")
    if (
        not value.strip()
        or value.startswith("pass://")
        or "${" in value
        or value.splitlines() != [value]
    ):
        raise ValueError(f"Missing or unsupported Proton Pass value for {key}.")
    return value


def render_env_quoted(proton_pass: str, fields: dict[str, str]) -> bytes:
    entries = []
    for key in sorted(fields):
        value = validate_single_line(key, fetch_reference(proton_pass, fields[key]))
        quoted = value.replace("\\", "\\\\").replace('"', '\\"')
        entries.append(f'{key}="{quoted}"\n')
    return "".join(entries).encode("utf-8")


def render_env_plain(proton_pass: str, fields: dict[str, str]) -> bytes:
    entries = []
    for key in sorted(fields):
        value = validate_single_line(key, fetch_reference(proton_pass, fields[key])).strip()
        if key == "TUNNEL_RELAY_HOST" and not PLAIN_HOST_RE.match(value):
            raise ValueError(f"Invalid TUNNEL_RELAY_HOST value: {value!r}")
        if key == "TUNNEL_RELAY_PORT":
            try:
                port = int(value)
            except ValueError as exc:
                raise ValueError(f"Invalid TUNNEL_RELAY_PORT value: {value!r}") from exc
            if not (1 <= port <= 65535):
                raise ValueError(f"TUNNEL_RELAY_PORT out of range: {port}")
        entries.append(f"{key}={value}\n")
    return "".join(entries).encode("utf-8")


def render_plain_secret(proton_pass: str, reference: str) -> bytes:
    value = validate_single_line(reference, fetch_reference(proton_pass, reference)).strip()
    return f"{value}\n".encode("utf-8")


def render_ssh_private_key(
    proton_pass: str,
    ssh_keygen: str,
    reference: str,
    expected_public_key: str,
) -> bytes:
    raw = fetch_reference(proton_pass, reference).replace("\r\n", "\n").strip() + "\n"
    if "BEGIN OPENSSH PRIVATE KEY" not in raw or "END OPENSSH PRIVATE KEY" not in raw:
        raise ValueError(f"Proton Pass reference {reference!r} does not contain an OpenSSH private key.")

    tmp_dir = Path(tempfile.mkdtemp(prefix="host-secrets-key-"))
    os.chmod(tmp_dir, 0o700)
    try:
        key_file = tmp_dir / "id_ed25519"
        fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(raw)
        derived_pub = subprocess.check_output(
            [ssh_keygen, "-y", "-f", str(key_file)],
            text=True,
        ).strip()
        if derived_pub != expected_public_key.strip():
            raise ValueError(
                f"Private key from {reference!r} does not match the tracked public key."
            )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return raw.encode("utf-8")


def render_secret(proton_pass: str, ssh_keygen: str, spec: dict) -> bytes:
    kind = spec["kind"]
    if kind == "env-quoted":
        return render_env_quoted(proton_pass, spec["fields"])
    if kind == "env-plain":
        return render_env_plain(proton_pass, spec["fields"])
    if kind == "plain-secret":
        return render_plain_secret(proton_pass, spec["reference"])
    if kind == "ssh-private-key":
        return render_ssh_private_key(
            proton_pass,
            ssh_keygen,
            spec["reference"],
            spec["expectedPublicKey"],
        )
    raise ValueError(f"Unsupported secret kind: {kind!r}")


def publish_host(
    proton_pass: str,
    ssh: str,
    ssh_keygen: str,
    target: dict,
    ssh_host: str | None = None,
    only_group: str | None = None,
) -> list[str]:
    secrets_list = target["secrets"]
    if only_group is not None:
        secrets_list = [s for s in secrets_list if s["group"] == only_group]
        if not secrets_list:
            raise ValueError(f"No secrets in group {only_group!r} for target.")

    lines = []
    published_paths = []
    for spec in secrets_list:
        content = render_secret(proton_pass, ssh_keygen, spec)
        path_b64 = base64.b64encode(spec["path"].encode("utf-8")).decode("ascii")
        data_b64 = base64.b64encode(content).decode("ascii")
        lines.append(f"{path_b64} {data_b64}\n")
        published_paths.append(spec["path"])

    destination = f"{target['username']}@{ssh_host or target['defaultSshHost']}"
    command = shlex.join(["bash", "-c", RECEIVE, "host-secrets"])
    subprocess.run(
        [ssh, "-T", destination, command],
        input="".join(lines).encode("ascii"),
        check=True,
    )
    for path in published_paths:
        print(f"Published secret to {destination}:{path}.")
    return published_paths


def parse_args(argv: list[str], targets: dict[str, dict]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="host-secrets",
        description="Publish Linux host secrets from Proton Pass over SSH.",
    )
    parser.add_argument("host", choices=sorted(targets))
    parser.add_argument(
        "--ssh-host",
        help="Override the SSH host alias used for transport (for example, iscas-r750xa-ts during bootstrap).",
    )
    parser.add_argument(
        "--only",
        choices=("hermes", "tunnel", "ghcr"),
        help="Publish only one secret group.",
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    inventory_path, proton_pass, ssh, ssh_keygen, *cli_args = argv
    targets = json.loads(Path(inventory_path).read_text())
    args = parse_args(cli_args, targets)
    publish_host(
        proton_pass=proton_pass,
        ssh=ssh,
        ssh_keygen=ssh_keygen,
        target=targets[args.host],
        ssh_host=args.ssh_host,
        only_group=args.only,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except subprocess.CalledProcessError as exc:
        sys.exit(f"host-secrets: external command failed ({exc.cmd[0]} exited {exc.returncode}).")
    except (OSError, ValueError) as exc:
        sys.exit(f"host-secrets: {exc}")
