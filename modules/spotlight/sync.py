from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EX_MISSING = 2
EX_INVALID_PATH = 3
EX_MDS_UNAVAILABLE = 75
EX_API_UNAVAILABLE = 78

HELPER_TIMEOUT_SECONDS = 10
SETTINGS_URL = "x-apple.systempreferences:com.apple.Spotlight-Settings.extension"


def warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


def note(message: str) -> None:
    print(f"note: {message}", file=sys.stderr)


def emit_fallback_warning(reason: str) -> None:
    warn(
        f"Spotlight exclusion sync skipped ({reason}). "
        f"Manage Search Privacy manually via `open {SETTINGS_URL}` "
        "(see docs/darwin.md)."
    )


def run_helper(helper: str, args: list[str]) -> tuple[int, bytes, str]:
    try:
        completed = subprocess.run(
            [helper, *args],
            capture_output=True,
            timeout=HELPER_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return EX_MDS_UNAVAILABLE, b"", f"timed out after {HELPER_TIMEOUT_SECONDS}s"
    except OSError as exc:
        return EX_API_UNAVAILABLE, b"", str(exc)
    return (
        completed.returncode,
        completed.stdout,
        completed.stderr.decode("utf-8", errors="replace").strip(),
    )


def load_declared_paths(config_path: Path) -> list[str]:
    data = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("exclusions"), list):
        raise ValueError(f"invalid config schema in {config_path}")
    exclusions = data["exclusions"]
    if not all(isinstance(item, str) for item in exclusions):
        raise ValueError(f"non-string exclusion in {config_path}")
    return exclusions


def load_managed_state(state_file: Path) -> set[str]:
    if not state_file.exists():
        return set()
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("unexpected state schema")
        version = data.get("version")
        if type(version) is not int or version != 1:
            raise ValueError(f"unsupported state version: {version!r}")
        managed = data.get("managed")
        if not isinstance(managed, list) or not all(isinstance(item, str) for item in managed):
            raise ValueError("invalid managed entries in state")
        return set(managed)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        warn(f"ignoring unreadable Spotlight state file {state_file}: {exc}")
        return set()


def write_managed_state(state_file: Path, managed: list[str]) -> None:
    payload_bytes = (
        json.dumps({"managed": sorted(managed), "version": 1}, indent=2) + "\n"
    ).encode("utf-8")
    if state_file.exists():
        try:
            if state_file.read_bytes() == payload_bytes:
                return
        except OSError:
            pass

    state_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp_path = tempfile.mkstemp(prefix=".spotlight-state-", dir=state_file.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload_bytes)
        os.replace(tmp_path, state_file)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def parse_nul_paths(stdout: bytes) -> list[str]:
    if not stdout:
        return []
    if not stdout.endswith(b"\0"):
        raise ValueError("unterminated NUL record from helper")
    records = stdout[:-1].split(b"\0")
    paths = [record.decode("utf-8") for record in records]
    if any(not path for path in paths):
        raise ValueError("empty path record from helper")
    return paths


def reconcile(
    helper: str,
    state_file: Path,
    declared_paths: list[str],
    dry_run: bool = False,
) -> int:
    previous_managed = load_managed_state(state_file)

    list_rc, list_out, list_err = run_helper(helper, ["list"])
    if list_rc in (EX_API_UNAVAILABLE, EX_MDS_UNAVAILABLE):
        emit_fallback_warning(list_err or f"helper exited {list_rc}")
        return 0
    if list_rc != 0:
        emit_fallback_warning(list_err or f"list failed with exit {list_rc}")
        return 0
    if list_err:
        warn(f"Spotlight helper list warning: {list_err}")

    try:
        current = set(parse_nul_paths(list_out))
    except ValueError as exc:
        emit_fallback_warning(f"invalid helper list output: {exc}")
        return 0

    desired_existing: list[str] = []
    seen_desired: set[str] = set()
    protected_declared: set[str] = set()
    canon_failed = False
    for raw_path in declared_paths:
        rc, out, err = run_helper(helper, ["canon", raw_path])
        norm_raw = raw_path.rstrip("/") or "/"
        if rc == 0:
            try:
                paths = parse_nul_paths(out)
            except ValueError as exc:
                warn(f"invalid canonical path returned for {raw_path}: {exc}")
                canon_failed = True
                continue
            if len(paths) != 1:
                warn(f"unexpected canonical path count ({len(paths)}) returned for {raw_path}")
                canon_failed = True
                continue
            canonical = paths[0]
            if canonical not in seen_desired:
                desired_existing.append(canonical)
                seen_desired.add(canonical)
        elif rc == EX_MISSING:
            protected_declared.add(norm_raw)
        elif rc == EX_INVALID_PATH:
            protected_declared.add(norm_raw)
            warn(f"skipping invalid Spotlight exclusion {raw_path}: {err or 'invalid path'}")
        elif rc in (EX_API_UNAVAILABLE, EX_MDS_UNAVAILABLE):
            emit_fallback_warning(err or f"helper exited {rc}")
            return 0
        else:
            canon_failed = True
            warn(f"failed to canonicalize Spotlight exclusion {raw_path}: {err or f'exit {rc}'}")

    to_add = [path for path in desired_existing if path not in current]
    if canon_failed:
        to_remove: list[str] = []
    else:
        to_remove = sorted(
            path
            for path in (previous_managed - seen_desired - protected_declared)
            if path in current
        )
    undeclared = sorted(current - seen_desired - previous_managed)

    if dry_run:
        for path in to_remove:
            print(f"[dry-run] would remove Spotlight exclusion: {path}")
        for path in to_add:
            print(f"[dry-run] would add Spotlight exclusion: {path}")
        for path in undeclared:
            note(f"undeclared Spotlight exclusion present: {path}")
        return 0

    mutated = False
    degraded = False
    attempted_adds: list[str] = []
    attempted_removes: list[str] = []
    succeeded_adds: set[str] = set()
    succeeded_removes: set[str] = set()

    # Remove before add so case-only renames on case-insensitive APFS converge in one pass.
    for path in to_remove:
        attempted_removes.append(path)
        rc, _, err = run_helper(helper, ["remove", path])
        if rc == 0:
            mutated = True
            succeeded_removes.add(path)
            print(f"Removed Spotlight exclusion: {path}")
        elif rc in (EX_API_UNAVAILABLE, EX_MDS_UNAVAILABLE):
            emit_fallback_warning(err or f"helper exited {rc}")
            degraded = True
            break
        else:
            warn(f"failed to remove Spotlight exclusion {path}: {err or f'exit {rc}'}")

    if not degraded:
        for path in to_add:
            attempted_adds.append(path)
            rc, _, err = run_helper(helper, ["add", path])
            if rc == 0:
                mutated = True
                succeeded_adds.add(path)
                print(f"Added Spotlight exclusion: {path}")
            elif rc in (EX_API_UNAVAILABLE, EX_MDS_UNAVAILABLE):
                emit_fallback_warning(err or f"helper exited {rc}")
                degraded = True
                break
            else:
                warn(f"failed to add Spotlight exclusion {path}: {err or f'exit {rc}'}")

    if degraded and not mutated:
        return 0

    # Keep unverified removals in managed state until a post-mutation list confirms removal.
    final_current = current | succeeded_adds
    if mutated and not degraded:
        after_rc, after_out, after_err = run_helper(helper, ["list"])
        if after_rc == 0:
            if after_err:
                warn(f"Spotlight helper list warning: {after_err}")
            try:
                final_current = set(parse_nul_paths(after_out))
            except ValueError as exc:
                warn(f"failed to parse Spotlight exclusions after update: {exc}")
            else:
                for path in attempted_adds:
                    if path in succeeded_adds and path not in final_current:
                        warn(f"Spotlight exclusion was not persisted after add: {path}")
                for path in attempted_removes:
                    if path in succeeded_removes and path in final_current:
                        warn(f"Spotlight exclusion still present after remove: {path}")
        else:
            warn(
                "failed to verify Spotlight exclusions after update: "
                f"{after_err or f'exit {after_rc}'}"
            )

    confirmed_desired = {path for path in seen_desired if path in final_current}
    retained_managed = {path for path in (previous_managed - seen_desired) if path in final_current}
    next_managed = sorted(confirmed_desired | retained_managed)
    try:
        write_managed_state(state_file, next_managed)
    except OSError as exc:
        warn(f"failed to save Spotlight exclusion state {state_file}: {exc}")

    for path in undeclared:
        if path in final_current:
            note(f"undeclared Spotlight exclusion present: {path}")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Synchronize declarative macOS Spotlight Search Privacy exclusions."
    )
    parser.add_argument("--helper", required=True, help="Path to spotlight-exclusions-helper")
    parser.add_argument("--state-file", required=True, type=Path, help="Managed state JSON file")
    parser.add_argument("--config", required=True, type=Path, help="Declared exclusions JSON file")
    parser.add_argument("--dry-run", action="store_true", help="Report changes without mutating")
    args = parser.parse_args(argv)

    declared_paths = load_declared_paths(args.config)
    return reconcile(
        helper=args.helper,
        state_file=args.state_file,
        declared_paths=declared_paths,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    raise SystemExit(main())
