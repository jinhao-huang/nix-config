"""Publish and supervise a dynamic Unix-socket reverse SSH tunnel on the relay host."""

from __future__ import annotations

import argparse
import errno
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import sys
import time


SOCKET_NAME_RE = re.compile(r"^s-[0-9]+-[0-9a-f]{8}\.sock$")
SSHD_COMMS = frozenset({"sshd", "sshd-session"})


def read_boot_id(boot_id_path: Path) -> str | None:
    try:
        value = boot_id_path.read_text().strip()
        return value or None
    except OSError:
        return None


def read_proc_info(proc_root: Path, pid: int) -> dict | None:
    proc_dir = proc_root / str(pid)
    try:
        st = proc_dir.stat()
        raw = (proc_dir / "stat").read_text()
    except OSError:
        return None

    open_paren = raw.find("(")
    close_paren = raw.rfind(")")
    if open_paren == -1 or close_paren == -1 or close_paren <= open_paren:
        return None

    comm = raw[open_paren + 1 : close_paren]
    rest = raw[close_paren + 2 :].split()
    if len(rest) <= 19:
        return None

    try:
        ppid = int(rest[1])
        starttime = int(rest[19])
    except ValueError:
        return None

    return {
        "pid": pid,
        "uid": st.st_uid,
        "comm": comm,
        "ppid": ppid,
        "starttime": starttime,
    }


def find_ancestor_sshd(proc_root: Path, start_pid: int, uid: int) -> dict | None:
    pid = start_pid
    visited: set[int] = set()
    for _ in range(16):
        if pid <= 1 or pid in visited:
            return None
        visited.add(pid)
        info = read_proc_info(proc_root, pid)
        if info is None or info["uid"] != uid:
            return None
        if info["comm"] in SSHD_COMMS:
            return info
        pid = info["ppid"]
    return None


def terminate_verified_process(
    proc_root: Path,
    current_boot_id: str | None,
    uid: int,
    saved_boot_id: str | None,
    pid: int | None,
    starttime: int | None,
    allowed_comms: frozenset[str] | None = None,
    exclude_pids: set[int] | None = None,
) -> bool:
    if pid is None or starttime is None or pid <= 1:
        return False
    if exclude_pids and pid in exclude_pids:
        return False
    if current_boot_id is not None and saved_boot_id != current_boot_id:
        return False

    info = read_proc_info(proc_root, pid)
    if info is None:
        return False
    if info["uid"] != uid or info["starttime"] != starttime:
        return False
    if allowed_comms is not None and info["comm"] not in allowed_comms:
        return False

    try:
        os.kill(pid, signal.SIGTERM)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return False


def validate_state_dir(state_dir: Path, uid: int) -> None:
    try:
        st = state_dir.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"State directory does not exist: {state_dir}") from exc

    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise ValueError(f"State directory must be a real directory: {state_dir}")
    if st.st_uid != uid:
        raise ValueError(f"State directory owner mismatch: {state_dir}")
    if stat.S_IMODE(st.st_mode) != 0o700:
        raise ValueError(f"State directory must have mode 0700: {state_dir}")


def validate_socket(state_dir: Path, sock_name: str, uid: int) -> Path:
    if not SOCKET_NAME_RE.match(sock_name):
        raise ValueError(f"Invalid socket name: {sock_name!r}")
    sock_path = state_dir / sock_name
    try:
        st = sock_path.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"Forwarded socket does not exist: {sock_path}") from exc

    if stat.S_ISLNK(st.st_mode) or not stat.S_ISSOCK(st.st_mode):
        raise ValueError(f"Forwarded path is not a Unix socket: {sock_path}")
    if st.st_uid != uid:
        raise ValueError(f"Forwarded socket owner mismatch: {sock_path}")
    return sock_path


def atomic_symlink(target: str, link_path: Path) -> None:
    tmp_link = link_path.parent / f".{link_path.name}.{os.getpid()}.tmp"
    try:
        tmp_link.unlink()
    except FileNotFoundError:
        pass
    os.symlink(target, tmp_link)
    try:
        os.replace(tmp_link, link_path)
    except Exception:
        try:
            tmp_link.unlink()
        except FileNotFoundError:
            pass
        raise


def atomic_write_json(path: Path, data: dict) -> None:
    tmp_path = path.parent / f".{path.name}.{os.getpid()}.tmp"
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(data, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass
        raise


def read_state(state_file: Path) -> dict | None:
    try:
        data = json.loads(state_file.read_text())
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def unlink_quietly(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def open_lock(state_dir: Path) -> int:
    return os.open(state_dir / ".lock", os.O_RDWR | os.O_CREAT, 0o600)


def sweep_stale_sockets(state_dir: Path, keep_name: str, stale_seconds: float, now: float) -> None:
    for entry in state_dir.iterdir():
        if entry.name == keep_name or not SOCKET_NAME_RE.match(entry.name):
            continue
        try:
            st = entry.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISSOCK(st.st_mode):
            continue
        if (now - st.st_mtime) > stale_seconds:
            unlink_quietly(entry)


def wait_for_heartbeats(stdin_fd: int, heartbeat_timeout: float) -> bool:
    """Wait for periodic stdin heartbeats. Returns True on timeout, False on EOF/signal."""
    wake_r, wake_w = os.pipe()
    os.set_blocking(wake_r, False)
    os.set_blocking(wake_w, False)
    stop_requested = False

    def handle_signal(_signum, _frame):
        nonlocal stop_requested
        stop_requested = True

    old_wakeup = signal.set_wakeup_fd(wake_w, warn_on_full_buffer=False)
    old_term = signal.signal(signal.SIGTERM, handle_signal)
    old_int = signal.signal(signal.SIGINT, handle_signal)
    old_hup = signal.signal(signal.SIGHUP, handle_signal)
    try:
        while not stop_requested:
            try:
                ready, _, _ = select.select([stdin_fd, wake_r], [], [], heartbeat_timeout)
            except InterruptedError:
                continue

            if not ready:
                return True

            if wake_r in ready:
                try:
                    os.read(wake_r, 64)
                except BlockingIOError:
                    pass
                if stop_requested:
                    return False

            if stdin_fd in ready:
                try:
                    chunk = os.read(stdin_fd, 4096)
                except OSError as exc:
                    if exc.errno == errno.EINTR:
                        continue
                    return False
                if not chunk:
                    return False
        return False
    finally:
        signal.signal(signal.SIGTERM, old_term)
        signal.signal(signal.SIGINT, old_int)
        signal.signal(signal.SIGHUP, old_hup)
        signal.set_wakeup_fd(old_wakeup)
        os.close(wake_r)
        os.close(wake_w)


def run_publish(
    state_dir: Path,
    sock_name: str,
    heartbeat_timeout: float,
    stale_seconds: float,
    stdin_fd: int = 0,
    proc_root: Path = Path("/proc"),
    boot_id_path: Path = Path("/proc/sys/kernel/random/boot_id"),
) -> int:
    uid = os.getuid()
    validate_state_dir(state_dir, uid)
    sock_path = validate_socket(state_dir, sock_name, uid)

    current_link = state_dir / "current.sock"
    state_file = state_dir / "state.json"
    boot_id = read_boot_id(boot_id_path)
    self_info = read_proc_info(proc_root, os.getpid())
    sshd_info = find_ancestor_sshd(proc_root, os.getppid(), uid)

    lock_fd = open_lock(state_dir)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        try:
            old_state = read_state(state_file)
            atomic_symlink(sock_name, current_link)

            new_state = {
                "socket": sock_name,
                "boot_id": boot_id,
                "publish_pid": os.getpid(),
                "publish_starttime": self_info["starttime"] if self_info else None,
                "sshd_pid": sshd_info["pid"] if sshd_info else None,
                "sshd_comm": sshd_info["comm"] if sshd_info else None,
                "sshd_starttime": sshd_info["starttime"] if sshd_info else None,
            }
            atomic_write_json(state_file, new_state)

            if old_state is not None and old_state.get("socket") != sock_name:
                exclude = {os.getpid()}
                if sshd_info is not None:
                    exclude.add(sshd_info["pid"])
                terminate_verified_process(
                    proc_root,
                    boot_id,
                    uid,
                    old_state.get("boot_id"),
                    old_state.get("publish_pid"),
                    old_state.get("publish_starttime"),
                    exclude_pids=exclude,
                )
                terminate_verified_process(
                    proc_root,
                    boot_id,
                    uid,
                    old_state.get("boot_id"),
                    old_state.get("sshd_pid"),
                    old_state.get("sshd_starttime"),
                    allowed_comms=SSHD_COMMS,
                    exclude_pids=exclude,
                )
                old_socket = old_state.get("socket")
                if isinstance(old_socket, str) and SOCKET_NAME_RE.match(old_socket):
                    unlink_quietly(state_dir / old_socket)

            sweep_stale_sockets(state_dir, sock_name, stale_seconds, time.time())
        finally:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)

        timed_out = False
        try:
            timed_out = wait_for_heartbeats(stdin_fd, heartbeat_timeout)
        finally:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            try:
                try:
                    if current_link.is_symlink() and os.readlink(current_link) == sock_name:
                        unlink_quietly(current_link)
                except OSError:
                    pass
                active_state = read_state(state_file)
                if active_state is not None and active_state.get("socket") == sock_name:
                    unlink_quietly(state_file)
                unlink_quietly(sock_path)
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)

        if timed_out:
            if sshd_info is not None:
                terminate_verified_process(
                    proc_root,
                    boot_id,
                    uid,
                    boot_id,
                    sshd_info["pid"],
                    sshd_info["starttime"],
                    allowed_comms=SSHD_COMMS,
                    exclude_pids={os.getpid()},
                )
            return 1
        return 0
    finally:
        os.close(lock_fd)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Publish dynamic reverse SSH tunnel socket.")
    parser.add_argument("--state-dir", required=True, type=Path)
    parser.add_argument("--heartbeat-timeout", type=float, default=60.0)
    parser.add_argument("--stale-seconds", type=float, default=120.0)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    sock_name = os.environ.get("SSH_ORIGINAL_COMMAND", "").strip()
    try:
        return run_publish(
            state_dir=args.state_dir,
            sock_name=sock_name,
            heartbeat_timeout=args.heartbeat_timeout,
            stale_seconds=args.stale_seconds,
        )
    except ValueError as exc:
        print(f"ssh-reverse-tunnel-publish: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
