"""Maintain a reverse SSH tunnel bound to a unique remote Unix socket with heartbeats."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys
import time


HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
MAX_SUN_PATH_BYTES = 104


def validate_credentials(credentials_dir: Path) -> tuple[Path, Path]:
    uid = os.getuid()
    try:
        dir_st = credentials_dir.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"Credentials directory does not exist: {credentials_dir}") from exc

    if stat.S_ISLNK(dir_st.st_mode) or not stat.S_ISDIR(dir_st.st_mode):
        raise ValueError(f"Credentials path must be a real directory: {credentials_dir}")
    if dir_st.st_uid != uid:
        raise ValueError(f"Credentials directory owner mismatch: {credentials_dir}")
    if stat.S_IMODE(dir_st.st_mode) != 0o700:
        raise ValueError(f"Credentials directory must have mode 0700: {credentials_dir}")

    relay_env = credentials_dir / "relay.env"
    key_file = credentials_dir / "id_ed25519"
    for path in (relay_env, key_file):
        try:
            st = path.lstat()
        except FileNotFoundError as exc:
            raise ValueError(f"Required credential file missing: {path}") from exc
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Credential file must be a regular file: {path}")
        if st.st_uid != uid:
            raise ValueError(f"Credential file owner mismatch: {path}")
        if stat.S_IMODE(st.st_mode) not in (0o600, 0o400):
            raise ValueError(f"Credential file must have mode 0600 or 0400: {path}")

    return relay_env, key_file


def read_relay_endpoint(environ: dict[str, str]) -> tuple[str, int]:
    host = environ.get("TUNNEL_RELAY_HOST", "").strip()
    port_raw = environ.get("TUNNEL_RELAY_PORT", "22").strip()
    if not host or not HOST_RE.match(host):
        raise ValueError("Invalid or missing TUNNEL_RELAY_HOST in relay.env.")
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid TUNNEL_RELAY_PORT: {port_raw!r}") from exc
    if not (1 <= port <= 65535):
        raise ValueError(f"TUNNEL_RELAY_PORT out of range: {port}")
    return host, port


def build_ssh_command(
    ssh_bin: str,
    key_file: Path,
    known_hosts: Path,
    relay_user: str,
    relay_host: str,
    relay_port: int,
    relay_host_key_alias: str,
    remote_state_dir: str,
    local_target: str,
    sock_name: str,
) -> list[str]:
    remote_sock = f"{remote_state_dir.rstrip('/')}/{sock_name}"
    if len(remote_sock.encode("utf-8")) > MAX_SUN_PATH_BYTES:
        raise ValueError(
            f"Remote Unix socket path exceeds {MAX_SUN_PATH_BYTES} bytes: {remote_sock}"
        )
    return [
        ssh_bin,
        "-F",
        "/dev/null",
        "-T",
        "-i",
        str(key_file),
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "IdentityAgent=none",
        "-o",
        "PreferredAuthentications=publickey",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "GlobalKnownHostsFile=/dev/null",
        "-o",
        f"UserKnownHostsFile={known_hosts}",
        "-o",
        f"HostKeyAlias={relay_host_key_alias}",
        "-o",
        "UpdateHostKeys=no",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ConnectTimeout=10",
        "-o",
        "ServerAliveInterval=15",
        "-o",
        "ServerAliveCountMax=3",
        "-o",
        "TCPKeepAlive=yes",
        "-p",
        str(relay_port),
        "-R",
        f"{remote_sock}:{local_target}",
        f"{relay_user}@{relay_host}",
        sock_name,
    ]


def run_client(args: argparse.Namespace) -> int:
    _, key_file = validate_credentials(args.credentials_dir)
    relay_host, relay_port = read_relay_endpoint(os.environ)
    sock_name = f"s-{int(time.time())}-{secrets.token_hex(4)}.sock"
    cmd = build_ssh_command(
        ssh_bin=args.ssh,
        key_file=key_file,
        known_hosts=args.known_hosts,
        relay_user=args.relay_user,
        relay_host=relay_host,
        relay_port=relay_port,
        relay_host_key_alias=args.relay_host_key_alias,
        remote_state_dir=args.remote_state_dir,
        local_target=args.local_target,
        sock_name=sock_name,
    )

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    stopping = False

    def forward_signal(signum, _frame):
        nonlocal stopping
        stopping = True
        if proc.poll() is None:
            proc.send_signal(signum)

    old_term = signal.signal(signal.SIGTERM, forward_signal)
    old_int = signal.signal(signal.SIGINT, forward_signal)
    try:
        assert proc.stdin is not None
        while True:
            try:
                return proc.wait(timeout=args.heartbeat_interval)
            except subprocess.TimeoutExpired:
                if stopping:
                    continue
                try:
                    proc.stdin.write(b"\n")
                    proc.stdin.flush()
                except (BrokenPipeError, OSError):
                    break
        try:
            proc.stdin.close()
        except OSError:
            pass
        return proc.wait()
    finally:
        signal.signal(signal.SIGTERM, old_term)
        signal.signal(signal.SIGINT, old_int)
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run reverse SSH tunnel client.")
    parser.add_argument("--ssh", required=True)
    parser.add_argument("--credentials-dir", required=True, type=Path)
    parser.add_argument("--known-hosts", required=True, type=Path)
    parser.add_argument("--relay-user", required=True)
    parser.add_argument("--relay-host-key-alias", required=True)
    parser.add_argument("--remote-state-dir", required=True)
    parser.add_argument("--local-target", required=True)
    parser.add_argument("--heartbeat-interval", type=float, default=15.0)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return run_client(args)
    except ValueError as exc:
        print(f"ssh-reverse-tunnel-client: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
