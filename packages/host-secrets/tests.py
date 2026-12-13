import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


def load_publish():
    spec = importlib.util.spec_from_file_location("host_secrets", Path(__file__).with_name("publish.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


publish = load_publish()


class HostSecretsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="host-secrets-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

        # Generate a real ED25519 keypair for verification tests.
        self.key_src = self.root / "gen_id_ed25519"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", str(self.key_src)],
            check=True,
        )
        self.private_key_pem = self.key_src.read_text()
        self.public_key_line = (self.root / "gen_id_ed25519.pub").read_text().strip()

        self.store = {
            "pass://Dev/DeepSeek/API Key": 'sk-val"with\\quote\n',
            "pass://Dev/Tunnel/Relay Host": "192.0.2.55\n",
            "pass://Dev/Tunnel/Relay Port": "22\n",
            "pass://Dev/Tunnel/Private Key": self.private_key_pem,
            "pass://Dev/GitHub GHCR Read Packages/token": "ghp_example_read_packages_only\n",
        }
        self.store_file = self.root / "pass-store.json"
        self.store_file.write_text(json.dumps(self.store))

        self.fake_pass = self.root / "fake-pass-cli"
        self.fake_pass.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            f"store = json.loads(open({str(self.store_file)!r}).read())\n"
            "assert sys.argv[1:3] == ['item', 'view']\n"
            "uri = sys.argv[3]\n"
            "if uri not in store:\n"
            "    sys.exit(1)\n"
            "sys.stdout.write(store[uri])\n"
        )
        os.chmod(self.fake_pass, 0o755)

        self.dest_log = self.root / "ssh-dest.txt"
        self.fake_ssh = self.root / "fake-ssh"
        self.fake_ssh.write_text(
            f"#!{sys.executable}\n"
            "import subprocess, sys\n"
            "assert sys.argv[1] == '-T'\n"
            f"open({str(self.dest_log)!r}, 'w').write(sys.argv[2])\n"
            "res = subprocess.run(['bash', '-c', sys.argv[3]])\n"
            "sys.exit(res.returncode)\n"
        )
        os.chmod(self.fake_ssh, 0o755)

    def test_publishes_all_groups_atomically_and_verifies_keypair(self):
        hermes_path = self.root / "remote/hermes/hermes.env"
        relay_env_path = self.root / "remote/tunnel/relay.env"
        priv_key_path = self.root / "remote/tunnel/id_ed25519"
        ghcr_token_path = self.root / "remote/ghcr/token"
        target = {
            "username": "huangjh",
            "defaultSshHost": "iscas-r750xa",
            "secrets": [
                {
                    "kind": "env-quoted",
                    "group": "hermes",
                    "path": str(hermes_path),
                    "fields": {"DEEPSEEK_API_KEY": "pass://Dev/DeepSeek/API Key"},
                },
                {
                    "kind": "env-plain",
                    "group": "tunnel",
                    "path": str(relay_env_path),
                    "fields": {
                        "TUNNEL_RELAY_HOST": "pass://Dev/Tunnel/Relay Host",
                        "TUNNEL_RELAY_PORT": "pass://Dev/Tunnel/Relay Port",
                    },
                },
                {
                    "kind": "ssh-private-key",
                    "group": "tunnel",
                    "path": str(priv_key_path),
                    "reference": "pass://Dev/Tunnel/Private Key",
                    "expectedPublicKey": self.public_key_line,
                },
                {
                    "kind": "plain-secret",
                    "group": "ghcr",
                    "path": str(ghcr_token_path),
                    "reference": "pass://Dev/GitHub GHCR Read Packages/token",
                },
            ],
        }

        publish.publish_host(
            proton_pass=str(self.fake_pass),
            ssh=str(self.fake_ssh),
            ssh_keygen="ssh-keygen",
            target=target,
            ssh_host="iscas-r750xa-ts",
        )

        self.assertEqual(self.dest_log.read_text(), "huangjh@iscas-r750xa-ts")
        self.assertEqual(hermes_path.read_text(), 'DEEPSEEK_API_KEY="sk-val\\"with\\\\quote"\n')
        self.assertEqual(
            relay_env_path.read_text(),
            "TUNNEL_RELAY_HOST=192.0.2.55\nTUNNEL_RELAY_PORT=22\n",
        )
        self.assertEqual(priv_key_path.read_text(), self.private_key_pem)
        self.assertEqual(ghcr_token_path.read_text(), "ghp_example_read_packages_only\n")
        for path in (hermes_path, relay_env_path, priv_key_path, ghcr_token_path):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)

    def test_only_ghcr_publishes_ghcr_secret_only(self):
        hermes_path = self.root / "remote/only/hermes.env"
        ghcr_token_path = self.root / "remote/only/token"
        target = {
            "username": "huangjh",
            "defaultSshHost": "iscas-r750xa",
            "secrets": [
                {
                    "kind": "env-quoted",
                    "group": "hermes",
                    "path": str(hermes_path),
                    "fields": {"DEEPSEEK_API_KEY": "pass://Dev/DeepSeek/API Key"},
                },
                {
                    "kind": "plain-secret",
                    "group": "ghcr",
                    "path": str(ghcr_token_path),
                    "reference": "pass://Dev/GitHub GHCR Read Packages/token",
                },
            ],
        }

        publish.publish_host(
            proton_pass=str(self.fake_pass),
            ssh=str(self.fake_ssh),
            ssh_keygen="ssh-keygen",
            target=target,
            only_group="ghcr",
        )
        self.assertFalse(hermes_path.exists())
        self.assertEqual(ghcr_token_path.read_text(), "ghp_example_read_packages_only\n")
        self.assertEqual(stat.S_IMODE(ghcr_token_path.stat().st_mode), 0o600)

    def test_rejects_mismatched_private_key(self):
        with self.assertRaises(ValueError):
            publish.render_ssh_private_key(
                str(self.fake_pass),
                "ssh-keygen",
                "pass://Dev/Tunnel/Private Key",
                "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMismatchedKey",
            )


if __name__ == "__main__":
    unittest.main()
