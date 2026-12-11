"""Disconnect-safe Linux Home Manager switch via a detached systemd user unit."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


UNIT_NAME = "nix-config-deploy-switch.service"
FOREGROUND_FLAGS = frozenset({"-n", "--dry-run", "-h", "--help", "--version"})
SAFE_PASSTHROUGH_ENV = (
    "HOME",
    "USER",
    "LOGNAME",
    "PATH",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_STATE_HOME",
    "XDG_CACHE_HOME",
    "XDG_RUNTIME_DIR",
    "NIX_CONFIG",
    "NIX_REMOTE",
    "NIX_SSL_CERT_FILE",
    "NIX_PROFILES",
)
MAX_RETAINED_LOGS = 10


def atomic_write_text(path: Path, text: str) -> None:
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
        raise


def atomic_symlink(target: str, link_path: Path) -> None:
    tmp = link_path.parent / f".{link_path.name}.{os.getpid()}.tmp"
    try:
        tmp.unlink()
    except FileNotFoundError:
        pass
    os.symlink(target, tmp)
    try:
        os.replace(tmp, link_path)
    except Exception:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
        raise


def should_run_foreground(hm_args: list[str]) -> bool:
    return any(arg in FOREGROUND_FLAGS for arg in hm_args)


def extract_nix_options(hm_args: list[str]) -> list[str]:
    extracted: list[str] = []
    idx = 0
    while idx < len(hm_args):
        arg = hm_args[idx]
        if arg == "--":
            break
        if arg == "--option" and idx + 2 < len(hm_args):
            extracted.extend(hm_args[idx : idx + 3])
            idx += 3
            continue
        idx += 1
    return extracted


def systemd_user_available(systemctl: str, env: dict[str, str]) -> bool:
    try:
        res = subprocess.run(
            [systemctl, "--user", "is-system-running"],
            capture_output=True,
            text=True,
            env=env,
        )
    except OSError:
        return False
    return res.stdout.strip() in {"running", "degraded"}


def query_unit_state(systemctl: str, unit: str, env: dict[str, str]) -> dict[str, str]:
    res = subprocess.run(
        [
            systemctl,
            "--user",
            "show",
            "--property=LoadState,ActiveState,SubState,ExecMainStatus",
            unit,
        ],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    info: dict[str, str] = {}
    for line in res.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            info[key] = value
    return info


def is_unit_busy(state: dict[str, str]) -> bool:
    active = state.get("ActiveState", "")
    sub = state.get("SubState", "")
    if active in {"activating", "deactivating", "reloading"}:
        return True
    return active == "active" and sub == "running"


def cleanup_stale_unit(systemctl: str, unit: str, env: dict[str, str]) -> None:
    state = query_unit_state(systemctl, unit, env)
    if is_unit_busy(state):
        raise RuntimeError(
            f"Another switch is already running in {unit}. "
            f"Inspect $XDG_RUNTIME_DIR/nix-config-deploy/last-switch.log."
        )
    active = state.get("ActiveState", "")
    if active in {"failed", "active"}:
        subprocess.run([systemctl, "--user", "stop", unit], env=env, capture_output=True)
        subprocess.run([systemctl, "--user", "reset-failed", unit], env=env, capture_output=True)


def prune_old_runs(run_dir: Path) -> None:
    logs = sorted(run_dir.glob("switch-*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_log in logs[MAX_RETAINED_LOGS:]:
        old_status = old_log.with_suffix(".status")
        for path in (old_log, old_status):
            try:
                path.unlink()
            except FileNotFoundError:
                pass


def drain_log(log_file: Path, offset: int) -> int:
    try:
        with log_file.open("rb") as handle:
            handle.seek(offset)
            chunk = handle.read()
            if chunk:
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
                return offset + len(chunk)
    except FileNotFoundError:
        pass
    return offset


def run_activation_worker(log_file: Path, status_file: Path, hm_cmd: list[str]) -> int:
    log_fd = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    devnull_fd = os.open(os.devnull, os.O_RDONLY)
    try:
        os.dup2(devnull_fd, 0)
        os.dup2(log_fd, 1)
        os.dup2(log_fd, 2)
    finally:
        os.close(log_fd)
        os.close(devnull_fd)

    result = subprocess.run(hm_cmd)
    atomic_write_text(status_file, f"{result.returncode}\n")
    return result.returncode


def run_detached_switch(args: argparse.Namespace, hm_args: list[str]) -> int:
    local_flags: list[str] = json.loads(args.local_flags_json)
    nix_option_flags: list[str] = json.loads(args.nix_options_json)
    hm_cmd = [
        f"{args.cli}/bin/home-manager",
        "switch",
        *nix_option_flags,
        *hm_args,
        "--flake",
        f"{args.repo_root}#{args.host}",
        *local_flags,
    ]

    if should_run_foreground(hm_args):
        os.execv(hm_cmd[0], hm_cmd)

    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")

    if not systemd_user_available(args.systemctl, env):
        print(
            "deploy: systemd --user is unavailable; running home-manager switch in foreground.",
            file=sys.stderr,
        )
        os.execv(hm_cmd[0], hm_cmd)

    if "--rollback" not in hm_args:
        build_cmd = [
            args.nix,
            "--extra-experimental-features",
            "nix-command flakes",
            "build",
            "--no-link",
            *nix_option_flags,
            *extract_nix_options(hm_args),
            *local_flags,
            args.build_attr,
        ]
        build_res = subprocess.run(build_cmd)
        if build_res.returncode != 0:
            return build_res.returncode

    cleanup_stale_unit(args.systemctl, UNIT_NAME, env)

    run_dir = Path(env["XDG_RUNTIME_DIR"]) / "nix-config-deploy"
    run_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(run_dir, 0o700)

    run_id = f"{int(time.time())}-{os.getpid()}"
    log_file = run_dir / f"switch-{run_id}.log"
    status_file = run_dir / f"switch-{run_id}.status"
    fd = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.close(fd)
    atomic_symlink(log_file.name, run_dir / "last-switch.log")
    prune_old_runs(run_dir)

    # Pass only variable names to --setenv so values never appear in /proc/<pid>/cmdline
    # and never forward proxy variables carrying sing-box credentials.
    setenv_flags = [f"--setenv={name}" for name in SAFE_PASSTHROUGH_ENV if name in env]
    start_cmd = [
        args.systemd_run,
        "--user",
        f"--unit={UNIT_NAME}",
        f"--working-directory={os.getcwd()}",
        "--property=RemainAfterExit=no",
        *setenv_flags,
        "--",
        sys.executable,
        str(Path(__file__).resolve()),
        "--run-activation",
        "--log-file",
        str(log_file),
        "--status-file",
        str(status_file),
        "--",
        *hm_cmd,
    ]
    subprocess.run(start_cmd, env=env, check=True)

    detached = False

    def handle_sigint(_signum, _frame):
        nonlocal detached
        detached = True

    old_int = signal.signal(signal.SIGINT, handle_sigint)
    offset = 0
    not_found_polls = 0
    try:
        while not detached:
            offset = drain_log(log_file, offset)
            if status_file.exists():
                break
            state = query_unit_state(args.systemctl, UNIT_NAME, env)
            if state.get("LoadState") == "not-found":
                not_found_polls += 1
                if not_found_polls >= 5:
                    break
            else:
                not_found_polls = 0
                if not is_unit_busy(state):
                    break
            time.sleep(0.1)
    finally:
        signal.signal(signal.SIGINT, old_int)

    if detached:
        print(
            f"\ndeploy: detached; activation continues in {UNIT_NAME} (log: {log_file}).",
            file=sys.stderr,
        )
        return 130

    drain_log(log_file, offset)

    if status_file.exists():
        try:
            return int(status_file.read_text().strip())
        except ValueError:
            pass

    state = query_unit_state(args.systemctl, UNIT_NAME, env)
    print(
        f"deploy: {UNIT_NAME} exited without writing status "
        f"(ActiveState={state.get('ActiveState')}, ExecMainStatus={state.get('ExecMainStatus')}). "
        f"Check {log_file}.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    if "--" in raw:
        split_at = raw.index("--")
        own_args, trailing = raw[:split_at], raw[split_at + 1 :]
    else:
        own_args, trailing = raw, []

    parser = argparse.ArgumentParser(description="Disconnect-safe Linux deploy switch.")
    parser.add_argument("--run-activation", action="store_true")
    parser.add_argument("--log-file", type=Path)
    parser.add_argument("--status-file", type=Path)
    parser.add_argument("--repo-root")
    parser.add_argument("--host")
    parser.add_argument("--cli")
    parser.add_argument("--nix")
    parser.add_argument("--systemctl")
    parser.add_argument("--systemd-run")
    parser.add_argument("--build-attr")
    parser.add_argument("--local-flags-json", default="[]")
    parser.add_argument("--nix-options-json", default="[]")
    args = parser.parse_args(own_args)

    if args.run_activation:
        if args.log_file is None or args.status_file is None or not trailing:
            raise ValueError("--run-activation requires --log-file, --status-file, and command.")
        return run_activation_worker(args.log_file, args.status_file, trailing)

    return run_detached_switch(args, trailing)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"deploy: {exc}", file=sys.stderr)
        sys.exit(1)
