from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SYNC_SCRIPT = Path(os.environ.get("SYNC_SCRIPT", str(Path(__file__).resolve().parent / "sync.py")))

STUB_BODY = """import json
import os
import sys
from pathlib import Path

db_path = Path(os.environ["STUB_DB"])
db = json.loads(db_path.read_text(encoding="utf-8"))
cmd = sys.argv[1]
arg = sys.argv[2] if len(sys.argv) > 2 else None
db.setdefault("calls", []).append([cmd] + ([arg] if arg is not None else []))

def save():
    db_path.write_text(json.dumps(db), encoding="utf-8")

def write_nul(text):
    sys.stdout.buffer.write(text.encode("utf-8") + b"\\0")
    sys.stdout.buffer.flush()

if cmd == "list":
    rcs = db.get("list_rcs")
    if isinstance(rcs, list) and rcs:
        rc = rcs.pop(0)
    else:
        rc = db.get("list_rc", 0)
    save()
    if rc != 0:
        sys.stderr.write(db.get("list_err", "list failed") + "\\n")
        sys.exit(rc)
    for item in db.get("current", []):
        write_nul(item)
    sys.exit(0)

if cmd == "canon":
    save()
    mapping = db.get("canon", {})
    if arg not in mapping:
        sys.exit(2)
    entry = mapping[arg]
    if isinstance(entry, int):
        if entry == 3:
            sys.stderr.write(f"invalid path: {arg}\\n")
        elif entry != 2:
            sys.stderr.write(f"canon failed ({entry}): {arg}\\n")
        sys.exit(entry)
    write_nul(entry)
    sys.exit(0)

if cmd == "add":
    fail_rc = db.get("add_fail", {}).get(arg, 0)
    if fail_rc != 0:
        save()
        sys.stderr.write(f"add failed for {arg}\\n")
        sys.exit(fail_rc)
    if arg not in db.get("drop_persist_add", []):
        if arg not in db["current"]:
            db["current"].append(arg)
    save()
    sys.exit(0)

if cmd == "remove":
    fail_rc = db.get("remove_fail", {}).get(arg, 0)
    if fail_rc != 0:
        save()
        sys.stderr.write(f"remove failed for {arg}\\n")
        sys.exit(fail_rc)
    if arg not in db.get("stick_persist_remove", []):
        if arg in db["current"]:
            db["current"].remove(arg)
    save()
    sys.exit(0)

save()
sys.exit(64)
"""


class SpotlightSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.stub = self.root / "stub-helper"
        self.stub.write_text(f"#!{sys.executable}\n{STUB_BODY}", encoding="utf-8")
        self.stub.chmod(0o755)
        self.db_path = self.root / "stub-db.json"
        self.state_file = self.root / "state" / "spotlight-exclusions.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_db(self, data: dict) -> None:
        self.db_path.write_text(json.dumps(data), encoding="utf-8")

    def read_db(self) -> dict:
        return json.loads(self.db_path.read_text(encoding="utf-8"))

    def write_state(self, managed: list[str], version: object = 1) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(
            json.dumps({"managed": managed, "version": version}),
            encoding="utf-8",
        )

    def read_state(self) -> dict:
        return json.loads(self.state_file.read_text(encoding="utf-8"))

    def run_sync(
        self,
        exclusions: list[str],
        dry_run: bool = False,
        helper: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        config_path = self.root / "config.json"
        config_path.write_text(json.dumps({"exclusions": exclusions}), encoding="utf-8")
        cmd = [
            sys.executable,
            str(SYNC_SCRIPT),
            "--helper",
            helper or str(self.stub),
            "--state-file",
            str(self.state_file),
            "--config",
            str(config_path),
        ]
        if dry_run:
            cmd.append("--dry-run")
        env = os.environ.copy()
        env["STUB_DB"] = str(self.db_path)
        return subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)

    def test_initial_add_skips_missing_and_steady_state_is_noop(self) -> None:
        self.write_db(
            {
                "current": [],
                "canon": {
                    "/Users/me/Codes": "/Users/me/Codes",
                    "/Users/me/Library/pnpm": "/Users/me/Library/pnpm",
                },
            }
        )

        res = self.run_sync(
            [
                "/Users/me/Codes",
                "/Users/me/Library/pnpm",
                "/Users/me/Library/Application Support/Zed",
            ]
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Added Spotlight exclusion: /Users/me/Codes", res.stdout)
        self.assertIn("Added Spotlight exclusion: /Users/me/Library/pnpm", res.stdout)
        self.assertEqual(res.stderr, "")
        self.assertEqual(
            self.read_db()["current"],
            ["/Users/me/Codes", "/Users/me/Library/pnpm"],
        )
        self.assertEqual(
            self.read_state(),
            {"managed": ["/Users/me/Codes", "/Users/me/Library/pnpm"], "version": 1},
        )

        # Second run should make zero mutations and not rewrite the state file.
        db = self.read_db()
        db["calls"] = []
        self.write_db(db)
        before_stat = self.state_file.stat()

        res2 = self.run_sync(
            [
                "/Users/me/Codes",
                "/Users/me/Library/pnpm",
                "/Users/me/Library/Application Support/Zed",
            ]
        )
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(res2.stdout, "")
        self.assertEqual(res2.stderr, "")
        calls = self.read_db()["calls"]
        self.assertFalse(any(c[0] in ("add", "remove") for c in calls))
        self.assertEqual(self.state_file.stat().st_ino, before_stat.st_ino)

    def test_declarative_removal_preserves_undeclared_and_reports_note(self) -> None:
        self.write_state(["/Users/me/Codes", "/Users/me/Old"])
        self.write_db(
            {
                "current": [
                    "/Users/me/Codes",
                    "/Users/me/Old",
                    "/Volumes/Backup",
                    "/Users/me/.other-app",
                ],
                "canon": {
                    "/Users/me/Codes": "/Users/me/Codes",
                },
            }
        )

        res = self.run_sync(["/Users/me/Codes"])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Removed Spotlight exclusion: /Users/me/Old", res.stdout)
        self.assertIn("note: undeclared Spotlight exclusion present: /Volumes/Backup", res.stderr)
        self.assertIn("note: undeclared Spotlight exclusion present: /Users/me/.other-app", res.stderr)
        self.assertEqual(
            set(self.read_db()["current"]),
            {"/Users/me/Codes", "/Volumes/Backup", "/Users/me/.other-app"},
        )
        self.assertEqual(self.read_state()["managed"], ["/Users/me/Codes"])

    def test_canonicalization_deduplicates_and_prevents_thrash(self) -> None:
        self.write_db(
            {
                "current": [],
                "canon": {
                    "/Users/me/Codes": "/Users/me/Codes",
                    "/users/me/codes/": "/Users/me/Codes",
                },
            }
        )

        res = self.run_sync(["/Users/me/Codes", "/users/me/codes/"])
        self.assertEqual(res.returncode, 0, res.stderr)
        add_calls = [c for c in self.read_db()["calls"] if c[0] == "add"]
        self.assertEqual(add_calls, [["add", "/Users/me/Codes"]])
        self.assertEqual(self.read_state()["managed"], ["/Users/me/Codes"])

        # Re-running with alternate casing/trailing slash must not thrash.
        db = self.read_db()
        db["calls"] = []
        self.write_db(db)
        res2 = self.run_sync(["/users/me/codes/"])
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertFalse(any(c[0] in ("add", "remove") for c in self.read_db()["calls"]))
        self.assertEqual(res2.stderr, "")

    def test_case_only_rename_removes_before_adding(self) -> None:
        self.write_state(["/Users/me/Codes"])
        self.write_db(
            {
                "current": ["/Users/me/Codes"],
                "canon": {
                    "/Users/me/Codes": "/Users/me/codes",
                },
            }
        )

        res = self.run_sync(["/Users/me/Codes"])
        self.assertEqual(res.returncode, 0, res.stderr)
        mut_calls = [c for c in self.read_db()["calls"] if c[0] in ("add", "remove")]
        self.assertEqual(
            mut_calls,
            [["remove", "/Users/me/Codes"], ["add", "/Users/me/codes"]],
        )
        self.assertEqual(self.read_db()["current"], ["/Users/me/codes"])
        self.assertEqual(self.read_state()["managed"], ["/Users/me/codes"])

    def test_invalid_symlink_warns_and_does_not_remove_managed_symlink_target(self) -> None:
        self.write_state(["/Users/me/ReplacedWithLink", "/Users/me/Old"])
        self.write_db(
            {
                "current": ["/Users/me/ReplacedWithLink", "/Users/me/Old"],
                "canon": {
                    "/Users/me/ReplacedWithLink": 3,
                    "/Users/me/BadLink": 3,
                    "/Users/me/Codes": "/Users/me/Codes",
                },
            }
        )

        res = self.run_sync(["/Users/me/ReplacedWithLink", "/Users/me/BadLink", "/Users/me/Codes"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("warning: skipping invalid Spotlight exclusion /Users/me/BadLink", res.stderr)
        self.assertIn(
            "warning: skipping invalid Spotlight exclusion /Users/me/ReplacedWithLink",
            res.stderr,
        )
        remove_calls = [c for c in self.read_db()["calls"] if c[0] == "remove"]
        self.assertEqual(remove_calls, [["remove", "/Users/me/Old"]])
        self.assertEqual(
            set(self.read_db()["current"]),
            {"/Users/me/ReplacedWithLink", "/Users/me/Codes"},
        )
        self.assertEqual(
            self.read_state()["managed"],
            ["/Users/me/Codes", "/Users/me/ReplacedWithLink"],
        )

    def test_deleted_managed_path_drops_from_state_and_missing_race_skips_remove(self) -> None:
        self.write_state(["/Users/me/Codes", "/Users/me/Deleted", "/Users/me/Racing"])
        self.write_db(
            {
                "current": ["/Users/me/Codes", "/Users/me/Racing"],
                "canon": {"/Users/me/Codes": "/Users/me/Codes"},
            }
        )

        # /Users/me/Deleted was removed from config and already gone from mds.
        # /Users/me/Racing is still declared but vanished between list and canon.
        res = self.run_sync(["/Users/me/Codes", "/Users/me/Racing"])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(any(c[0] == "remove" for c in self.read_db()["calls"]))
        self.assertEqual(self.read_state()["managed"], ["/Users/me/Codes", "/Users/me/Racing"])

    def test_failed_and_sticky_mutations_keep_managed_state_accurate(self) -> None:
        self.write_state(["/Users/me/StickyFail", "/Users/me/StickyPersist"])
        self.write_db(
            {
                "current": ["/Users/me/StickyFail", "/Users/me/StickyPersist"],
                "canon": {
                    "/Users/me/FlakyAdd": "/Users/me/FlakyAdd",
                    "/Users/me/SilentDrop": "/Users/me/SilentDrop",
                },
                "add_fail": {"/Users/me/FlakyAdd": 1},
                "drop_persist_add": ["/Users/me/SilentDrop"],
                "remove_fail": {"/Users/me/StickyFail": 1},
                "stick_persist_remove": ["/Users/me/StickyPersist"],
            }
        )

        res = self.run_sync(["/Users/me/FlakyAdd", "/Users/me/SilentDrop"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("failed to add Spotlight exclusion /Users/me/FlakyAdd", res.stderr)
        self.assertIn("was not persisted after add: /Users/me/SilentDrop", res.stderr)
        self.assertIn("failed to remove Spotlight exclusion /Users/me/StickyFail", res.stderr)
        self.assertIn("still present after remove: /Users/me/StickyPersist", res.stderr)
        self.assertNotIn("undeclared Spotlight exclusion present: /Users/me/StickyFail", res.stderr)
        self.assertNotIn("undeclared Spotlight exclusion present: /Users/me/StickyPersist", res.stderr)
        self.assertEqual(
            self.read_state()["managed"],
            ["/Users/me/StickyFail", "/Users/me/StickyPersist"],
        )

    def test_post_mutation_list_failure_retains_unverified_removals(self) -> None:
        self.write_state(["/Users/me/Old"])
        self.write_db(
            {
                "list_rcs": [0, 75],
                "list_err": "mds unavailable on verify",
                "current": ["/Users/me/Old"],
                "canon": {"/Users/me/New": "/Users/me/New"},
            }
        )

        res = self.run_sync(["/Users/me/New"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("failed to verify Spotlight exclusions after update", res.stderr)
        # /Users/me/Old stays in managed until a later list confirms removal.
        self.assertEqual(
            self.read_state()["managed"],
            ["/Users/me/New", "/Users/me/Old"],
        )

        # Next run sees /Users/me/Old is absent from mds and drops it with zero mutations.
        db = self.read_db()
        db["list_rcs"] = [0]
        db["calls"] = []
        self.write_db(db)
        res2 = self.run_sync(["/Users/me/New"])
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertFalse(any(c[0] in ("add", "remove") for c in self.read_db()["calls"]))
        self.assertEqual(self.read_state()["managed"], ["/Users/me/New"])

    def test_canon_unavailable_degrades_and_canon_error_skips_removals(self) -> None:
        self.write_state(["/Users/me/Protected", "/Users/me/Old"])
        self.write_db(
            {
                "current": ["/Users/me/Protected", "/Users/me/Old"],
                "canon": {
                    "/Users/me/Protected": 75,
                },
            }
        )

        res = self.run_sync(["/Users/me/Protected"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("x-apple.systempreferences:com.apple.Spotlight-Settings.extension", res.stderr)
        self.assertFalse(any(c[0] in ("add", "remove") for c in self.read_db()["calls"]))
        self.assertEqual(self.read_state()["managed"], ["/Users/me/Protected", "/Users/me/Old"])

        # Per-path canon error (e.g. TCC EPERM) must skip removals to protect declared paths.
        self.write_db(
            {
                "current": ["/Users/me/Protected", "/Users/me/Old"],
                "canon": {
                    "/Users/me/Protected": 1,
                    "/Users/me/New": "/Users/me/New",
                },
            }
        )
        res2 = self.run_sync(["/Users/me/Protected", "/Users/me/New"])
        self.assertEqual(res2.returncode, 0)
        self.assertIn("failed to canonicalize Spotlight exclusion /Users/me/Protected", res2.stderr)
        self.assertFalse(any(c[0] == "remove" for c in self.read_db()["calls"]))
        self.assertIn("/Users/me/New", self.read_db()["current"])
        self.assertEqual(
            self.read_state()["managed"],
            ["/Users/me/New", "/Users/me/Old", "/Users/me/Protected"],
        )

    def test_unavailable_api_or_zero_mutation_degrade_preserves_state(self) -> None:
        self.write_state(["/Users/me/Codes"])
        before_bytes = self.state_file.read_bytes()

        for list_rc in (78, 75):
            self.write_db({"list_rc": list_rc, "current": [], "canon": {}})
            res = self.run_sync(["/Users/me/Codes"])
            self.assertEqual(res.returncode, 0)
            self.assertIn(
                "x-apple.systempreferences:com.apple.Spotlight-Settings.extension",
                res.stderr,
            )
            self.assertEqual(self.state_file.read_bytes(), before_bytes)

        # Missing helper binary triggers OSError -> graceful fallback.
        res_missing = self.run_sync(["/Users/me/Codes"], helper=str(self.root / "no-such-helper"))
        self.assertEqual(res_missing.returncode, 0)
        self.assertIn(
            "x-apple.systempreferences:com.apple.Spotlight-Settings.extension",
            res_missing.stderr,
        )
        self.assertEqual(self.state_file.read_bytes(), before_bytes)

        # Initial list succeeds, but first write degrades with zero mutations -> preserve state.
        self.write_db(
            {
                "current": [],
                "canon": {"/Users/me/New": "/Users/me/New"},
                "add_fail": {"/Users/me/New": 78},
            }
        )
        res_write = self.run_sync(["/Users/me/New"])
        self.assertEqual(res_write.returncode, 0)
        self.assertIn(
            "x-apple.systempreferences:com.apple.Spotlight-Settings.extension",
            res_write.stderr,
        )
        self.assertEqual(self.state_file.read_bytes(), before_bytes)

    def test_corrupt_non_utf8_and_unsupported_version_state_recover_safely(self) -> None:
        bad_payloads = [
            b"{corrupt json",
            b"\xff\xfe\x00\x01",
            json.dumps({"managed": ["/Users/me/Existing"], "version": 2}).encode("utf-8"),
            json.dumps({"managed": ["/Users/me/Existing"], "version": True}).encode("utf-8"),
            json.dumps({"managed": [123], "version": 1}).encode("utf-8"),
        ]
        for raw in bad_payloads:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_bytes(raw)
            self.write_db(
                {
                    "current": ["/Users/me/Existing"],
                    "canon": {"/Users/me/Codes": "/Users/me/Codes"},
                }
            )

            res = self.run_sync(["/Users/me/Codes"])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("ignoring unreadable Spotlight state file", res.stderr)
            self.assertEqual(
                set(self.read_db()["current"]),
                {"/Users/me/Existing", "/Users/me/Codes"},
            )
            self.assertEqual(self.read_state(), {"managed": ["/Users/me/Codes"], "version": 1})

    def test_special_characters_survive_nul_protocol(self) -> None:
        cr_path = "/Users/me/Dir\rWithCR"
        nl_path = "/Users/me/Dir\nWithNL"
        ls_path = "/Users/me/Dir\u2028Unicode"
        self.write_db(
            {
                "current": [nl_path, ls_path],
                "canon": {cr_path: cr_path},
            }
        )

        res = self.run_sync([cr_path])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(set(self.read_db()["current"]), {cr_path, nl_path, ls_path})
        self.assertEqual(self.read_state()["managed"], [cr_path])
        self.assertIn(f"note: undeclared Spotlight exclusion present: {ls_path}", res.stderr)

    def test_preexisting_takeover_and_clearing_all_exclusions(self) -> None:
        self.write_db(
            {
                "current": ["/Users/me/.codex/worktrees", "/Volumes/Backup"],
                "canon": {"/Users/me/.codex/worktrees": "/Users/me/.codex/worktrees"},
            }
        )

        res = self.run_sync(["/Users/me/.codex/worktrees"])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(any(c[0] in ("add", "remove") for c in self.read_db()["calls"]))
        self.assertEqual(self.read_state()["managed"], ["/Users/me/.codex/worktrees"])

        res2 = self.run_sync([])
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(self.read_db()["current"], ["/Volumes/Backup"])
        self.assertEqual(self.read_state()["managed"], [])
        self.assertIn("note: undeclared Spotlight exclusion present: /Volumes/Backup", res2.stderr)

    def test_dry_run_makes_no_mutations_or_state_writes(self) -> None:
        self.write_db(
            {
                "current": ["/Volumes/Backup"],
                "canon": {"/Users/me/Codes": "/Users/me/Codes"},
            }
        )

        res = self.run_sync(["/Users/me/Codes"], dry_run=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("[dry-run] would add Spotlight exclusion: /Users/me/Codes", res.stdout)
        self.assertIn("note: undeclared Spotlight exclusion present: /Volumes/Backup", res.stderr)
        self.assertFalse(self.state_file.parent.exists())
        self.assertFalse(any(c[0] in ("add", "remove") for c in self.read_db()["calls"]))

        # Existing state file must also remain untouched during dry-run removal preview.
        self.write_state(["/Users/me/Old"])
        before_bytes = self.state_file.read_bytes()
        before_ino = self.state_file.stat().st_ino
        self.write_db(
            {
                "current": ["/Users/me/Old", "/Volumes/Backup"],
                "canon": {"/Users/me/Codes": "/Users/me/Codes"},
            }
        )
        res2 = self.run_sync(["/Users/me/Codes"], dry_run=True)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertIn("[dry-run] would remove Spotlight exclusion: /Users/me/Old", res2.stdout)
        self.assertIn("[dry-run] would add Spotlight exclusion: /Users/me/Codes", res2.stdout)
        self.assertEqual(self.state_file.read_bytes(), before_bytes)
        self.assertEqual(self.state_file.stat().st_ino, before_ino)
        self.assertFalse(any(c[0] in ("add", "remove") for c in self.read_db()["calls"]))


class RealHelperSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.helper = os.environ.get("REAL_HELPER")
        if not self.helper:
            self.skipTest("REAL_HELPER not set (non-Darwin check)")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_helper(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [self.helper, *args],
            capture_output=True,
            check=False,
        )

    def test_real_helper_canon_and_validation(self) -> None:
        real_dir = self.root / "MyDir"
        real_dir.mkdir()
        special_dir = self.root / "Space 测试\rDir"
        special_dir.mkdir()
        unreadable_dir = self.root / "NoReadPerm"
        unreadable_dir.mkdir()
        symlink_dir = self.root / "SymDir"
        symlink_dir.symlink_to(real_dir)
        dangling_sym = self.root / "DanglingSym"
        dangling_sym.symlink_to(self.root / "does-not-exist")
        reg_file = self.root / "file.txt"
        reg_file.write_text("hi", encoding="utf-8")

        res_dir = self.run_helper("canon", f"{real_dir}/")
        self.assertEqual(res_dir.returncode, 0, res_dir.stderr)
        self.assertEqual(res_dir.stdout, os.path.realpath(real_dir).encode("utf-8") + b"\0")

        if (self.root / "mydir").exists():
            res_case = self.run_helper("canon", str(self.root / "mydir"))
            self.assertEqual(res_case.returncode, 0, res_case.stderr)
            self.assertEqual(res_case.stdout, os.path.realpath(real_dir).encode("utf-8") + b"\0")

        res_special = self.run_helper("canon", str(special_dir))
        self.assertEqual(res_special.returncode, 0, res_special.stderr)
        self.assertEqual(res_special.stdout, os.path.realpath(special_dir).encode("utf-8") + b"\0")

        for root_arg in ("/", "///"):
            res_root = self.run_helper("canon", root_arg)
            self.assertEqual(res_root.returncode, 0, res_root.stderr)
            self.assertEqual(res_root.stdout, b"/\0")

        if os.geteuid() != 0:
            unreadable_dir.chmod(0o000)
            try:
                res_unreadable = self.run_helper("canon", str(unreadable_dir))
                self.assertEqual(res_unreadable.returncode, 1)
            finally:
                unreadable_dir.chmod(0o755)

        for invalid_arg in (
            str(symlink_dir),
            f"{symlink_dir}/",
            str(dangling_sym),
            str(reg_file),
            f"{reg_file}/child",
            "relative/path",
            "",
        ):
            res_inv = self.run_helper("canon", invalid_arg)
            self.assertEqual(res_inv.returncode, 3, f"expected 3 for {invalid_arg!r}")

        self.assertEqual(self.run_helper("canon", str(self.root / "does-not-exist")).returncode, 2)

        # CLI add/remove input validation (never mutates live Spotlight state).
        long_path = "/" + ("a" * 1024)
        for cmd in ("add", "remove"):
            self.assertEqual(self.run_helper(cmd, "relative/path").returncode, 3)
            self.assertEqual(self.run_helper(cmd, long_path).returncode, 3)
            self.assertEqual(self.run_helper(cmd, str(symlink_dir)).returncode, 3)
            self.assertEqual(self.run_helper(cmd, f"{symlink_dir}/").returncode, 3)
        self.assertEqual(self.run_helper("add", str(reg_file)).returncode, 3)

        self.assertEqual(self.run_helper().returncode, 64)
        self.assertEqual(self.run_helper("list", "/extra").returncode, 64)
        self.assertEqual(self.run_helper("canon").returncode, 64)


if __name__ == "__main__":
    unittest.main(verbosity=2)
