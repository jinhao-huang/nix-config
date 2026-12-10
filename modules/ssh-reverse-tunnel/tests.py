import importlib.util
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


publish = load_module("tunnel_publish", "publish.py")
client = load_module("tunnel_client", "client.py")


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="tun-pub-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state_dir = self.root / "state"
        self.state_dir.mkdir(mode=0o700)
        os.chmod(self.state_dir, 0o700)
        self.sockets: list[socket.socket] = []

    def tearDown(self):
        for sock in self.sockets:
            sock.close()

    def make_unix_socket(self, name: str) -> Path:
        path = self.state_dir / name
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(str(path))
        self.sockets.append(sock)
        return path

    def test_rejects_invalid_names_and_bad_permissions(self):
        with self.assertRaises(ValueError):
            publish.validate_socket(self.state_dir, "../escape.sock", os.getuid())
        with self.assertRaises(ValueError):
            publish.validate_socket(self.state_dir, "bad.sock", os.getuid())
        regular = self.state_dir / "s-100-deadbeef.sock"
        regular.write_text("not a socket")
        with self.assertRaises(ValueError):
            publish.validate_socket(self.state_dir, regular.name, os.getuid())

        bad_dir = self.root / "open"
        bad_dir.mkdir(mode=0o755)
        os.chmod(bad_dir, 0o755)
        with self.assertRaises(ValueError):
            publish.validate_state_dir(bad_dir, os.getuid())

    def test_proc_parsing_ancestor_lookup_and_boot_id_guard(self):
        proc = self.root / "proc"
        boot_id = self.root / "boot_id"
        boot_id.write_text("boot-1\n")
        # Create fake chain: 300 (python) -> 200 (bash) -> 100 (sshd-session) -> 1 (init)
        for pid, comm, ppid, start in (
            (300, "python3", 200, 3000),
            (200, "bash", 100, 2000),
            (100, "sshd-session", 1, 1000),
        ):
            d = proc / str(pid)
            d.mkdir(parents=True)
            fields = ["S", str(ppid)] + ["0"] * 17 + [str(start)]
            (d / "stat").write_text(f"{pid} ({comm}) " + " ".join(fields) + "\n")

        ancestor = publish.find_ancestor_sshd(proc, 300, os.getuid())
        assert ancestor is not None
        self.assertEqual(ancestor["pid"], 100)
        self.assertEqual(ancestor["comm"], "sshd-session")
        self.assertEqual(ancestor["starttime"], 1000)

        with mock.patch("os.kill") as mock_kill:
            # Mismatched boot_id refuses to kill
            self.assertFalse(
                publish.terminate_verified_process(
                    proc, "boot-2", os.getuid(), "boot-1", 100, 1000, publish.SSHD_COMMS
                )
            )
            # Mismatched starttime refuses to kill (PID reuse protection)
            self.assertFalse(
                publish.terminate_verified_process(
                    proc, "boot-1", os.getuid(), "boot-1", 100, 9999, publish.SSHD_COMMS
                )
            )
            # Matching tuple sends SIGTERM
            self.assertTrue(
                publish.terminate_verified_process(
                    proc, "boot-1", os.getuid(), "boot-1", 100, 1000, publish.SSHD_COMMS
                )
            )
            mock_kill.assert_called_once()

    def test_heartbeat_timeout_cleans_current_and_socket(self):
        sock_name = "s-1000-aabbccdd.sock"
        sock_path = self.make_unix_socket(sock_name)
        r_fd, w_fd = os.pipe()
        try:
            rc = publish.run_publish(
                state_dir=self.state_dir,
                sock_name=sock_name,
                heartbeat_timeout=0.2,
                stale_seconds=120.0,
                stdin_fd=r_fd,
                proc_root=self.root / "no-proc",
                boot_id_path=self.root / "no-boot",
            )
        finally:
            os.close(r_fd)
            os.close(w_fd)
        self.assertEqual(rc, 1)
        self.assertFalse((self.state_dir / "current.sock").exists())
        self.assertFalse(sock_path.exists())

    def test_atomic_takeover_preserves_new_current_and_fresh_concurrent_socket(self):
        s1 = "s-1000-11111111.sock"
        s2 = "s-1001-22222222.sock"
        s3 = "s-1002-33333333.sock"
        stale = "s-0900-00000000.sock"

        p1 = self.make_unix_socket(s1)
        p2 = self.make_unix_socket(s2)
        p3 = self.make_unix_socket(s3)
        p_stale = self.make_unix_socket(stale)
        old_time = time.time() - 300
        os.utime(p_stale, (old_time, old_time))

        pub_script = str(Path(__file__).with_name("publish.py"))
        proc1 = subprocess.Popen(
            [
                sys.executable,
                pub_script,
                "--state-dir",
                str(self.state_dir),
                "--heartbeat-timeout",
                "5",
                "--stale-seconds",
                "120",
            ],
            stdin=subprocess.PIPE,
            env=dict(os.environ, SSH_ORIGINAL_COMMAND=s1),
        )
        proc2 = None
        try:
            deadline = time.time() + 3.0
            while time.time() < deadline:
                cur = self.state_dir / "current.sock"
                if cur.is_symlink() and os.readlink(cur) == s1:
                    break
                time.sleep(0.02)
            self.assertEqual(os.readlink(self.state_dir / "current.sock"), s1)

            # Session #2 publishes while Session #1 is still running and s3 is freshly bound.
            proc2 = subprocess.Popen(
                [
                    sys.executable,
                    pub_script,
                    "--state-dir",
                    str(self.state_dir),
                    "--heartbeat-timeout",
                    "5",
                    "--stale-seconds",
                    "120",
                ],
                stdin=subprocess.PIPE,
                env=dict(os.environ, SSH_ORIGINAL_COMMAND=s2),
            )
            assert proc2.stdin is not None
            proc2.stdin.write(b"\n")
            proc2.stdin.flush()

            deadline = time.time() + 3.0
            while time.time() < deadline:
                cur = self.state_dir / "current.sock"
                if cur.is_symlink() and os.readlink(cur) == s2:
                    break
                time.sleep(0.02)
            self.assertEqual(os.readlink(self.state_dir / "current.sock"), s2)
            self.assertFalse(p1.exists())
            self.assertFalse(p_stale.exists())
            # Fresh concurrent socket s3 must NOT be deleted.
            self.assertTrue(p3.exists())

            # Close Session #1; it must NOT unlink current.sock pointing to s2.
            assert proc1.stdin is not None
            proc1.stdin.close()
            self.assertEqual(proc1.wait(timeout=3.0), 0)
            self.assertEqual(os.readlink(self.state_dir / "current.sock"), s2)

            # Close Session #2; it must clean up current.sock and s2.
            proc2.stdin.close()
            self.assertEqual(proc2.wait(timeout=3.0), 0)
            self.assertFalse(p2.exists())
            self.assertFalse((self.state_dir / "current.sock").exists())
        finally:
            for proc in (proc1, proc2):
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.wait()


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="tun-cli-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cred_dir = self.root / "creds"
        self.cred_dir.mkdir(mode=0o700)
        os.chmod(self.cred_dir, 0o700)
        self.relay_env = self.cred_dir / "relay.env"
        self.key_file = self.cred_dir / "id_ed25519"
        self.relay_env.write_text("TUNNEL_RELAY_HOST=192.0.2.10\nTUNNEL_RELAY_PORT=22\n")
        self.key_file.write_text("dummy-key\n")
        os.chmod(self.relay_env, 0o600)
        os.chmod(self.key_file, 0o600)

    def test_validates_permissions_and_endpoint(self):
        self.assertEqual(client.validate_credentials(self.cred_dir), (self.relay_env, self.key_file))
        os.chmod(self.key_file, 0o644)
        with self.assertRaises(ValueError):
            client.validate_credentials(self.cred_dir)
        os.chmod(self.key_file, 0o600)

        self.assertEqual(
            client.read_relay_endpoint({"TUNNEL_RELAY_HOST": "192.0.2.10", "TUNNEL_RELAY_PORT": "22"}),
            ("192.0.2.10", 22),
        )
        with self.assertRaises(ValueError):
            client.read_relay_endpoint({"TUNNEL_RELAY_HOST": "-bad", "TUNNEL_RELAY_PORT": "22"})
        with self.assertRaises(ValueError):
            client.read_relay_endpoint({"TUNNEL_RELAY_HOST": "192.0.2.10", "TUNNEL_RELAY_PORT": "70000"})

    def test_build_ssh_command_and_heartbeat_loop(self):
        known_hosts = self.root / "known_hosts"
        known_hosts.write_text("iscas-square ssh-ed25519 AAAA\n")
        cmd = client.build_ssh_command(
            ssh_bin="/usr/bin/ssh",
            key_file=self.key_file,
            known_hosts=known_hosts,
            relay_user="huangjh26",
            relay_host="192.0.2.10",
            relay_port=22,
            relay_host_key_alias="iscas-square",
            remote_state_dir="/home/huangjh26/.local/state/ssh-reverse-tunnel/iscas-r750xa",
            local_target="127.0.0.1:22",
            sock_name="s-1700000000-deadbeef.sock",
        )
        self.assertIn("-F", cmd)
        self.assertIn("IdentityAgent=none", cmd)
        self.assertIn("HostKeyAlias=iscas-square", cmd)
        self.assertIn("ExitOnForwardFailure=yes", cmd)

        with self.assertRaises(ValueError):
            client.build_ssh_command(
                ssh_bin="/usr/bin/ssh",
                key_file=self.key_file,
                known_hosts=known_hosts,
                relay_user="u",
                relay_host="192.0.2.10",
                relay_port=22,
                relay_host_key_alias="a",
                remote_state_dir="/" + "a" * 90,
                local_target="127.0.0.1:22",
                sock_name="s-1700000000-deadbeef.sock",
            )

        # Verify fake ssh receives two periodic heartbeats and returns its exit code.
        fake_ssh = self.root / "fake-ssh"
        fake_ssh.write_text(
            f"#!{sys.executable}\n"
            "import sys\n"
            "count = 0\n"
            "for line in sys.stdin:\n"
            "    count += 1\n"
            "    if count >= 2:\n"
            "        sys.exit(42)\n"
        )
        os.chmod(fake_ssh, 0o755)
        env = dict(os.environ, TUNNEL_RELAY_HOST="192.0.2.10", TUNNEL_RELAY_PORT="22")
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("client.py")),
                "--ssh",
                str(fake_ssh),
                "--credentials-dir",
                str(self.cred_dir),
                "--known-hosts",
                str(known_hosts),
                "--relay-user",
                "huangjh26",
                "--relay-host-key-alias",
                "iscas-square",
                "--remote-state-dir",
                "/tmp/t",
                "--local-target",
                "127.0.0.1:22",
                "--heartbeat-interval",
                "0.05",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 42)


if __name__ == "__main__":
    unittest.main()
