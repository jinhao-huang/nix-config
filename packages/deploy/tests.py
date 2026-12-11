import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def load_switch():
    spec = importlib.util.spec_from_file_location("switch_linux", Path(__file__).with_name("switch-linux.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


switch_linux = load_switch()


class DeployLinuxSwitchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="deploy-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.runtime_dir = self.root / "runtime"
        self.runtime_dir.mkdir(mode=0o700)

        self.state_file = self.root / "unit-state.json"
        self.state_file.write_text(
            json.dumps(
                {
                    "LoadState": "not-found",
                    "ActiveState": "inactive",
                    "SubState": "dead",
                    "ExecMainStatus": "0",
                }
            )
        )
        self.args_log = self.root / "systemd-run-args.json"
        self.build_log = self.root / "build-args.json"
        self.hm_log = self.root / "hm-args.json"

        self.fake_nix = self.root / "fake-nix"
        self.fake_nix.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            f"open({str(self.build_log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        )
        os.chmod(self.fake_nix, 0o755)

        self.fake_systemctl = self.root / "fake-systemctl"
        self.fake_systemctl.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            f"state_path = {str(self.state_file)!r}\n"
            "args = sys.argv[1:]\n"
            "if args == ['--user', 'is-system-running']:\n"
            "    print('running')\n"
            "    sys.exit(0)\n"
            "if args[:2] == ['--user', 'show']:\n"
            "    data = json.loads(open(state_path).read())\n"
            "    for k, v in data.items():\n"
            "        print(f'{k}={v}')\n"
            "    sys.exit(0)\n"
            "if args[:2] in (['--user', 'stop'], ['--user', 'reset-failed']):\n"
            "    open(state_path, 'w').write(json.dumps({'LoadState': 'not-found', 'ActiveState': 'inactive', 'SubState': 'dead', 'ExecMainStatus': '0'}))\n"
            "    sys.exit(0)\n"
            "sys.exit(1)\n"
        )
        os.chmod(self.fake_systemctl, 0o755)

        self.fake_systemd_run = self.root / "fake-systemd-run"
        self.fake_systemd_run.write_text(
            f"#!{sys.executable}\n"
            "import json, subprocess, sys\n"
            f"open({str(self.args_log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
            f"open({str(self.state_file)!r}, 'w').write(json.dumps({{'LoadState': 'loaded', 'ActiveState': 'active', 'SubState': 'running', 'ExecMainStatus': '0'}}))\n"
            "sep = sys.argv.index('--')\n"
            "cmd = sys.argv[sep + 1:]\n"
            "subprocess.Popen(cmd, start_new_session=True)\n"
        )
        os.chmod(self.fake_systemd_run, 0o755)

        self.fake_cli = self.root / "cli"
        (self.fake_cli / "bin").mkdir(parents=True)
        self.fake_hm = self.fake_cli / "bin" / "home-manager"
        self.fake_hm.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys, time\n"
            f"open({str(self.hm_log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
            "print('line-1: starting activation', flush=True)\n"
            "time.sleep(0.15)\n"
            "print('line-2: completed activation', flush=True)\n"
            "sys.exit(int(os.environ.get('FAKE_HM_RC', '0')))\n"
        )
        os.chmod(self.fake_hm, 0o755)

    def test_foreground_build_and_detached_activation_strips_proxy_env(self):
        env = dict(
            os.environ,
            XDG_RUNTIME_DIR=str(self.runtime_dir),
            https_proxy="http://user:SUPERSECRET@127.0.0.1:21009",
            HTTPS_PROXY="http://user:SUPERSECRET@127.0.0.1:21009",
        )
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("switch-linux.py")),
                "--repo-root",
                str(self.root),
                "--host",
                "iscas-r750xa",
                "--cli",
                str(self.fake_cli),
                "--nix",
                str(self.fake_nix),
                "--systemctl",
                str(self.fake_systemctl),
                "--systemd-run",
                str(self.fake_systemd_run),
                "--build-attr",
                f"{self.root}#homeConfigurations.iscas-r750xa.activationPackage",
                "--local-flags-json",
                "[]",
                "--",
                "-b",
                "before-hm",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("line-1: starting activation", res.stdout)
        self.assertIn("line-2: completed activation", res.stdout)

        # Build must not receive Home Manager-specific -b before-hm flag.
        build_args = json.loads(self.build_log.read_text())
        self.assertNotIn("-b", build_args)
        self.assertIn(f"{self.root}#homeConfigurations.iscas-r750xa.activationPackage", build_args)

        # systemd-run argv must NEVER include proxy variables or secret values.
        sr_args = json.loads(self.args_log.read_text())
        joined = " ".join(sr_args)
        self.assertNotIn("SUPERSECRET", joined)
        self.assertNotIn("https_proxy", joined)
        self.assertNotIn("HTTPS_PROXY", joined)
        self.assertIn("--setenv=PATH", sr_args)
        self.assertTrue((self.runtime_dir / "nix-config-deploy" / "last-switch.log").is_symlink())

    def test_rejects_concurrent_busy_unit(self):
        self.state_file.write_text(
            json.dumps(
                {
                    "LoadState": "loaded",
                    "ActiveState": "active",
                    "SubState": "running",
                    "ExecMainStatus": "0",
                }
            )
        )
        with self.assertRaises(RuntimeError):
            switch_linux.cleanup_stale_unit(
                str(self.fake_systemctl), switch_linux.UNIT_NAME, dict(os.environ)
            )

    def test_propagates_activation_failure_exit_code(self):
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.runtime_dir), FAKE_HM_RC="7")
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("switch-linux.py")),
                "--repo-root",
                str(self.root),
                "--host",
                "iscas-r750xa",
                "--cli",
                str(self.fake_cli),
                "--nix",
                str(self.fake_nix),
                "--systemctl",
                str(self.fake_systemctl),
                "--systemd-run",
                str(self.fake_systemd_run),
                "--build-attr",
                f"{self.root}#homeConfigurations.iscas-r750xa.activationPackage",
                "--local-flags-json",
                "[]",
                "--",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 7)
        self.assertIn("line-2: completed activation", res.stdout)

    def test_nix_options_injected_into_build_and_hm_before_user_args(self):
        nix_opts = [
            "--option",
            "extra-substituters",
            "https://cache.numtide.com?priority=50",
            "--option",
            "extra-trusted-public-keys",
            "niks3.numtide.com-1:testkey",
        ]
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.runtime_dir))
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("switch-linux.py")),
                "--repo-root",
                str(self.root),
                "--host",
                "iscas-r750xa",
                "--cli",
                str(self.fake_cli),
                "--nix",
                str(self.fake_nix),
                "--systemctl",
                str(self.fake_systemctl),
                "--systemd-run",
                str(self.fake_systemd_run),
                "--build-attr",
                f"{self.root}#homeConfigurations.iscas-r750xa.activationPackage",
                "--local-flags-json",
                "[]",
                "--nix-options-json",
                json.dumps(nix_opts),
                "--",
                "-b",
                "before-hm",
                "--option",
                "substituters",
                "https://cache.nixos.org",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        user_override = ["--option", "substituters", "https://cache.nixos.org"]
        build_args = json.loads(self.build_log.read_text())
        self.assertEqual(
            build_args[:4],
            ["--extra-experimental-features", "nix-command flakes", "build", "--no-link"],
        )
        self.assertEqual(build_args[4 : 4 + len(nix_opts)], nix_opts)
        self.assertEqual(
            build_args[4 + len(nix_opts) : 4 + len(nix_opts) + len(user_override)],
            user_override,
        )
        self.assertNotIn("-b", build_args)

        hm_args = json.loads(self.hm_log.read_text())
        self.assertEqual(hm_args[0], "switch")
        self.assertEqual(hm_args[1 : 1 + len(nix_opts)], nix_opts)
        self.assertEqual(
            hm_args[1 + len(nix_opts) : 1 + len(nix_opts) + 2 + len(user_override)],
            ["-b", "before-hm", *user_override],
        )

    def test_nix_options_injected_on_foreground_dry_run(self):
        nix_opts = [
            "--option",
            "extra-substituters",
            "https://cache.numtide.com?priority=50",
        ]
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.runtime_dir))
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("switch-linux.py")),
                "--repo-root",
                str(self.root),
                "--host",
                "iscas-r750xa",
                "--cli",
                str(self.fake_cli),
                "--nix",
                str(self.fake_nix),
                "--systemctl",
                str(self.fake_systemctl),
                "--systemd-run",
                str(self.fake_systemd_run),
                "--build-attr",
                f"{self.root}#homeConfigurations.iscas-r750xa.activationPackage",
                "--local-flags-json",
                "[]",
                "--nix-options-json",
                json.dumps(nix_opts),
                "--",
                "-n",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(self.build_log.exists())
        hm_args = json.loads(self.hm_log.read_text())
        self.assertEqual(hm_args[1 : 1 + len(nix_opts)], nix_opts)
        self.assertIn("-n", hm_args)
        self.assertLess(hm_args.index("extra-substituters"), hm_args.index("-n"))

    def test_nix_options_injected_on_non_systemd_fallback(self):
        nix_opts = [
            "--option",
            "extra-substituters",
            "https://cache.numtide.com?priority=50",
        ]
        offline_systemctl = self.root / "offline-systemctl"
        offline_systemctl.write_text(f"#!{sys.executable}\nimport sys\nsys.exit(1)\n")
        os.chmod(offline_systemctl, 0o755)
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.runtime_dir))
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("switch-linux.py")),
                "--repo-root",
                str(self.root),
                "--host",
                "iscas-r750xa",
                "--cli",
                str(self.fake_cli),
                "--nix",
                str(self.fake_nix),
                "--systemctl",
                str(offline_systemctl),
                "--systemd-run",
                str(self.fake_systemd_run),
                "--build-attr",
                f"{self.root}#homeConfigurations.iscas-r750xa.activationPackage",
                "--local-flags-json",
                "[]",
                "--nix-options-json",
                json.dumps(nix_opts),
                "--",
                "-b",
                "before-hm",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(self.build_log.exists())
        hm_args = json.loads(self.hm_log.read_text())
        self.assertEqual(hm_args[1 : 1 + len(nix_opts)], nix_opts)
        self.assertLess(hm_args.index("extra-substituters"), hm_args.index("-b"))


if __name__ == "__main__":
    unittest.main()
