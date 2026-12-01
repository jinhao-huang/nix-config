"""Tests for profiles/home/ensure-linger.sh."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class LingerTests(unittest.TestCase):
    def exercise(self, mode):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            loginctl = root / "loginctl"
            loginctl.write_text(
                "#!/usr/bin/env python3\n"
                "import os,sys\nfrom pathlib import Path\n"
                "root=Path(os.environ['LINGER_FIXTURE']); mode=os.environ['LINGER_CASE']\n"
                "if 'enable-linger' in sys.argv:\n"
                " (root/'enabled').touch(); sys.exit(1 if mode=='denied' else 0)\n"
                "count=root/'queries'; n=int(count.read_text())+1 if count.exists() else 1; count.write_text(str(n))\n"
                "if mode=='query-error' or (mode=='verify-error' and n>1): sys.exit(1)\n"
                "if mode=='unexpected': print('unknown')\n"
                "elif mode=='empty': print('')\n"
                "elif mode in ('yes','manager-error') or (n>1 and mode!='no-effect'): print('yes')\n"
                "else: print('no')\n"
            )
            systemctl = root / "systemctl"
            systemctl.write_text('#!/bin/sh\n[ "$LINGER_CASE" != manager-error ]\n')
            loginctl.chmod(0o700)
            systemctl.chmod(0o700)
            environment = dict(os.environ)
            environment.update(
                PATH=str(root) + os.pathsep + environment["PATH"],
                LINGER_CASE=mode,
                LINGER_FIXTURE=str(root),
            )
            helper = Path(__file__).resolve().with_name("ensure-linger.sh")
            result = subprocess.run(
                ["bash", "-euo", "pipefail", str(helper)],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            return (
                result,
                (root / "enabled").exists(),
                int((root / "queries").read_text()),
            )

    def test_enabled_state_is_unchanged(self):
        result, enabled, queries = self.exercise("yes")
        self.assertEqual(result.returncode, 0)
        self.assertFalse(enabled)
        self.assertEqual(queries, 1)

    def test_disabled_state_is_enabled_and_verified(self):
        result, enabled, queries = self.exercise("no")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(enabled)
        self.assertEqual(queries, 2)

    def test_every_linger_and_user_manager_failure_is_explicit(self):
        for mode in (
            "query-error",
            "denied",
            "verify-error",
            "no-effect",
            "unexpected",
            "empty",
            "manager-error",
        ):
            with self.subTest(mode=mode):
                result, _, _ = self.exercise(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
