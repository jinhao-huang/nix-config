import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest


PLACEHOLDER = "/tmp/placeholder-overridden-per-test"


class CredentialHelperTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.token_file = self.root / "token"
        self.token = 'test-token-"quoted"\\backslash'

        src = Path(os.environ["HELPER_SCRIPT"]).read_text(encoding="utf-8")
        assert PLACEHOLDER in src, "Expected tokenFile placeholder in helper script"
        self.helper = self.root / "docker-credential-ghcr"
        self.helper.write_text(src.replace(PLACEHOLDER, str(self.token_file)), encoding="utf-8")
        os.chmod(self.helper, 0o700)

        self.write_token(self.token + "\n", mode=0o600)

    def write_token(self, content: str, mode: int = 0o600):
        self.token_file.write_text(content, encoding="utf-8")
        os.chmod(self.token_file, mode)

    def run_helper(self, *arguments, payload="ghcr.io"):
        return subprocess.run(
            [str(self.helper), *arguments],
            input=payload,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_get_returns_docker_credentials_for_fixed_account(self):
        result = self.run_helper("get")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {"Username": "test-user", "Secret": self.token},
        )
        self.assertEqual(result.stderr, "")

    def test_get_accepts_newline_and_crlf_token_and_registry(self):
        self.write_token(self.token + "\r\n", mode=0o600)
        result = self.run_helper("get", payload="ghcr.io\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["Secret"], self.token)

    def test_other_registries_never_receive_github_credentials(self):
        for registry in ("docker.io", "ghcr.io.evil.example", "", "ghcr.io\nevil"):
            with self.subTest(registry=registry):
                result = self.run_helper("get", payload=registry)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(
                    result.stdout.strip(), "credentials not found in native keychain"
                )
                self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_missing_token_reports_recovery_without_leaking_secret(self):
        self.token_file.unlink()
        result = self.run_helper("get")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("host-secrets", result.stdout)
        self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_group_or_world_readable_token_is_rejected(self):
        os.chmod(self.token_file, 0o644)
        self.assertEqual(stat.S_IMODE(self.token_file.stat().st_mode), 0o644)
        result = self.run_helper("get")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("0600", result.stdout)
        self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_symlink_token_is_rejected(self):
        real_file = self.root / "real-token"
        real_file.write_text(self.token + "\n", encoding="utf-8")
        os.chmod(real_file, 0o600)
        self.token_file.unlink()
        self.token_file.symlink_to(real_file)
        result = self.run_helper("get")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_empty_or_multiline_token_is_rejected(self):
        for bad in ("", "\n", "line1\nline2\n"):
            with self.subTest(bad=bad):
                self.write_token(bad, mode=0o600)
                result = self.run_helper("get")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("single non-empty token line", result.stdout)
                self.assertNotIn("line1", result.stdout + result.stderr)

    def test_list_contains_account_but_no_token(self):
        result = self.run_helper("list", payload="unused")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"ghcr.io": "test-user"})
        self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_list_is_empty_without_valid_token(self):
        self.token_file.unlink()
        result = self.run_helper("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {})
        self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_store_and_erase_preserve_managed_credentials(self):
        for action in ("store", "erase"):
            with self.subTest(action=action):
                result = self.run_helper(
                    action, payload=json.dumps({"Secret": self.token})
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Credentials are managed by host-secrets", result.stdout)
                self.assertNotIn(self.token, result.stdout + result.stderr)

    def test_invalid_actions_fail_without_leaking_token(self):
        for arguments in ((), ("unknown",), ("get", "extra")):
            with self.subTest(arguments=arguments):
                result = self.run_helper(*arguments)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(self.token, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
