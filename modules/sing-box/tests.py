"""Failure-oriented tests for sing-box runtime preparation, activation, and with-proxy."""

import importlib.util
import json
import os
import socket
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location(
    "sing_box_runtime", Path(__file__).with_name("runtime.py")
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.root.chmod(0o700)
        self.config = self.root / "config/sing-box"
        self.config.mkdir(parents=True, mode=0o700)
        request = self.config / "subscription.curl"
        request.write_text('url = "https://example.invalid/private-token"\n')
        request.chmod(0o600)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        self.policy = {
            "configDirectory": str(self.config),
            "stateDirectory": str(self.root / "state"),
            "requestFile": str(request),
            "nodesFile": None,
            "credentialsFile": str(self.root / "state/auth.json"),
            "username": "tester",
            "curl": "curl",
            "systemctl": "systemctl",
            "singBox": "/test/sing-box",
            "packageId": "original-package",
            "listenPort": port,
            "noProxy": ["localhost", "127.0.0.1", "internal"],
            "baseConfig": {
                "inbounds": [{"type": "mixed", "listen_port": port}],
                "route": {"final": "proxy"},
                "outbounds": [{"type": "direct", "tag": "direct"}],
            },
        }
        self.runtime = module.Runtime(self.policy)
        self.runtime.initialize()
        self.document = {
            "outbounds": [
                {"type": "vless", "tag": "node-a", "server": "example.invalid"}
            ]
        }
        self.downloads = 0
        self.download_status = 0
        self.check_status = 0
        self.process = mock.patch.object(
            module.subprocess, "run", side_effect=self.subprocess
        )
        self.process.start()
        self.addCleanup(self.process.stop)

    def subprocess(self, arguments, **kwargs):
        if arguments[0] == "curl":
            self.downloads += 1
            Path(arguments[arguments.index("--output") + 1]).write_text(
                json.dumps(self.document)
            )
            self.assertNotIn("https_proxy", kwargs["env"])
            return subprocess.CompletedProcess(arguments, self.download_status)
        if arguments[1] == "check":
            kwargs["stderr"].write("private validation diagnostic")
            return subprocess.CompletedProcess(arguments, self.check_status)
        return subprocess.CompletedProcess(arguments, 0, stdout="")

    def active_snapshot(self):
        candidate = self.runtime.prepare()
        self.runtime.publish("current", candidate)
        return candidate

    def configure_local_nodes(self, document, *, subscription=False):
        path = self.config / "nodes.json"
        path.write_text(json.dumps(document))
        path.chmod(0o600)
        self.policy["nodesFile"] = str(path)
        if not subscription:
            self.policy["requestFile"] = None
        self.runtime = module.Runtime(self.policy)
        return path

    def test_only_independent_nodes_are_imported(self):
        self.document.update(
            {"inbounds": [{"type": "tun"}], "dns": {"unknown-new-field": True}}
        )
        self.document["outbounds"] += [
            {"type": "direct", "tag": "direct"},
            {"type": "selector", "tag": "proxy"},
        ]
        self.document["outbounds"][0]["domain_resolver"] = "provider-only-dns"
        config = module.read_json(self.runtime.prepare() / "config.json")
        self.assertEqual(
            [o["type"] for o in config["outbounds"]], ["direct", "urltest", "vless"]
        )
        self.assertEqual(config["outbounds"][-1]["tag"], "node/subscription/node-a")
        self.assertEqual(config["outbounds"][-1]["domain_resolver"], "local-dns")
        self.assertEqual(config["inbounds"][0]["type"], "mixed")

    def test_dependencies_unknown_types_duplicates_and_empty_sources_fail(self):
        invalid = [
            [{"type": "vless", "tag": "x", "detour": "missing"}],
            [{"type": "vless", "tag": "x", "tls": {"certificate_path": "private.pem"}}],
            [{"type": "wireguard", "tag": "x"}],
            [{"type": [], "tag": "x"}],
            [{"type": "vless", "tag": "x"}, {"type": "vless", "tag": "x"}],
            [{"type": "selector", "tag": "proxy"}],
        ]
        for source in ("subscription", "local"):
            for outbounds in invalid:
                with (
                    self.subTest(source=source, outbounds=outbounds),
                    self.assertRaises(module.Failure),
                ):
                    module.import_nodes({"outbounds": outbounds}, source)

    def test_local_nodes_need_no_subscription_and_keep_module_policy(self):
        self.runtime.request.unlink()
        self.document.update(
            {"inbounds": [{"type": "tun"}], "route": {"final": "foreign"}}
        )
        self.document["outbounds"] += [{"type": "selector", "tag": "foreign"}]
        path = self.configure_local_nodes(self.document)
        original = path.read_bytes()
        snapshot = self.runtime.prepare()
        config = module.read_json(snapshot / "config.json")
        self.assertEqual(self.downloads, 0)
        self.assertFalse((snapshot / "download.log").exists())
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(config["route"]["final"], "proxy")
        self.assertEqual(config["outbounds"][-1]["tag"], "node/local/node-a")

    def test_local_and_subscription_nodes_share_a_group_without_tag_collisions(self):
        local = {
            "outbounds": [
                {"type": "trojan", "tag": "node-a", "server": "local.invalid"}
            ]
        }
        self.configure_local_nodes(local, subscription=True)
        config = module.read_json(self.runtime.prepare() / "config.json")
        tags = ["node/local/node-a", "node/subscription/node-a"]
        self.assertEqual(config["outbounds"][1]["outbounds"], tags)
        self.assertEqual([n["tag"] for n in config["outbounds"][2:]], tags)
        self.assertEqual(self.downloads, 1)

    def test_local_node_reordering_keeps_service(self):
        nodes = [
            {"type": "trojan", "tag": tag, "server": "local.invalid"}
            for tag in ("b", "a")
        ]
        path = self.configure_local_nodes({"outbounds": nodes})
        old = self.active_snapshot()
        nodes.reverse()
        path.write_text(json.dumps({"outbounds": nodes}))
        candidate = self.runtime.prepare()
        self.assertEqual(
            (old / "config.json").read_bytes(), (candidate / "config.json").read_bytes()
        )
        with (
            mock.patch.object(self.runtime, "ready", return_value=True),
            mock.patch.object(self.runtime, "restart") as restart,
        ):
            self.runtime.apply(candidate)
        restart.assert_not_called()

    def test_invalid_sources_and_size_limit_preserve_current(self):
        old = self.active_snapshot()
        invalid = [
            '{"outbounds": ["private-password',
            "[]",
            '{"outbounds": []}',
            '{"outbounds": [{"type": "private-password", "tag": "x"}]}',
            'vless://private-password@example.invalid:443',
        ]
        for content in invalid:
            with self.subTest(content=content):
                path = self.configure_local_nodes(self.document, subscription=True)
                path.write_text(content)
                with self.assertRaises(module.Failure) as failure:
                    self.runtime.prepare()
                self.assertNotIn("private-password", str(failure.exception))
                self.assertEqual(self.runtime.snapshot(), old)

        path = self.configure_local_nodes(self.document)
        with path.open("wb") as stream:
            stream.truncate(module.SOURCE_SIZE_LIMIT + 1)
        with self.assertRaisesRegex(module.Failure, "8 MiB"):
            self.runtime.prepare()
        self.assertEqual(self.runtime.snapshot(), old)

    def test_download_and_validation_failure_preserve_current(self):
        old = self.active_snapshot()
        for failure in ("download_status", "check_status"):
            with (
                self.subTest(failure=failure),
                mock.patch.object(self.runtime, "preflight_port"),
            ):
                setattr(self, failure, 1)
                with self.assertRaises(module.Failure):
                    self.runtime.prepare()
                self.assertEqual(self.runtime.snapshot(), old)
                setattr(self, failure, 0)

    def test_permissions_repair_only_managed_paths_and_reject_symlinks(self):
        local = self.configure_local_nodes(self.document, subscription=True)
        self.runtime.authentication()
        for path in (self.runtime.request, local, self.runtime.credentials):
            path.chmod(0o644)
        for path in (self.config, self.runtime.state, self.runtime.snapshots):
            path.chmod(0o755)
        self.runtime.check_inputs(allow_permission_repair=True)
        self.runtime.initialize()
        for path in (self.runtime.request, local, self.runtime.credentials):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        for path in (self.config, self.runtime.state, self.runtime.snapshots):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)

        # Read-only 0400 is preserved.
        self.runtime.request.chmod(0o400)
        self.runtime.initialize()
        self.assertEqual(stat.S_IMODE(self.runtime.request.stat().st_mode), 0o400)

        # External files are never auto-repaired.
        external = self.root / "external.json"
        external.write_text("{}")
        external.chmod(0o644)
        ext_runtime = module.Runtime(dict(self.policy, requestFile=str(external)))
        with self.assertRaises(module.Failure):
            ext_runtime.initialize()
        self.assertEqual(stat.S_IMODE(external.stat().st_mode), 0o644)

        # Symlinked inputs and managed dirs are rejected.
        target = self.config / "target"
        target.write_text('url = "https://example.invalid"\n')
        self.runtime.request.unlink()
        self.runtime.request.symlink_to(target)
        with self.assertRaises(module.Failure):
            self.runtime.initialize()

    def test_private_locations_inside_git_are_rejected(self):
        (self.root / ".git").mkdir()
        with self.assertRaisesRegex(module.Failure, "outside Git"):
            self.runtime.prepare()
        self.assertEqual(self.downloads, 0)

    def test_occupied_port_requires_matching_current_port_and_authentication(self):
        self.active_snapshot()
        port = self.policy["listenPort"]
        with (
            socket.socket() as listener,
            mock.patch.object(self.runtime, "ready") as ready,
        ):
            listener.bind(("127.0.0.1", port))
            listener.listen()
            ready.return_value = True
            self.runtime.preflight_port(port)
            ready.return_value = False
            with self.assertRaises(module.Failure):
                self.runtime.preflight_port(port)

    def test_ready_requires_active_service_and_valid_socks_authentication(self):
        snapshot = self.active_snapshot()
        with mock.patch.object(module.socket, "create_connection") as connect:
            connection = connect.return_value.__enter__.return_value
            for active, response, expected in (
                (False, [], False),
                (True, [b"\x05\x00"], False),
                (True, [b"\x05\x02", b"\x01\x01"], False),
                (True, [b"\x05\x02", b"\x01\x00"], True),
            ):
                with self.subTest(active=active, response=response):
                    connection.recv.side_effect = response
                    result = subprocess.CompletedProcess([], 0 if active else 3)
                    with mock.patch.object(
                        self.runtime, "systemctl", return_value=result
                    ):
                        self.assertEqual(self.runtime.ready(snapshot), expected)
                    if not active:
                        connect.assert_not_called()

    def test_package_change_restarts_and_startup_failure_rolls_back(self):
        old = self.active_snapshot()
        self.policy["packageId"] = "updated-package"
        candidate = self.runtime.prepare()
        with (
            mock.patch.object(self.runtime, "ready", return_value=True),
            mock.patch.object(self.runtime, "restart") as restart,
        ):
            self.runtime.apply(candidate)
        restart.assert_called_once_with(candidate)

        old2 = self.runtime.snapshot()
        self.policy["packageId"] = "broken-package"
        bad = self.runtime.prepare()

        def fail_new(snapshot):
            if snapshot == bad:
                raise module.Failure("injected startup failure")

        with (
            mock.patch.object(self.runtime, "restart", side_effect=fail_new),
            self.assertRaisesRegex(
                module.Failure,
                "previous configuration is running with the current sing-box package",
            ),
        ):
            self.runtime.apply(bad)
        self.assertEqual(self.runtime.snapshot(), old2)

    def test_initial_startup_failure_removes_current(self):
        candidate = self.runtime.prepare()
        with (
            mock.patch.object(
                self.runtime, "restart", side_effect=module.Failure("failed")
            ),
            self.assertRaisesRegex(module.Failure, "no previous configuration exists"),
        ):
            self.runtime.apply(candidate)
        self.assertIsNone(self.runtime.snapshot())

    def test_upgrade_keeps_legacy_snapshot_usable_before_apply_and_after_rollback(self):
        old = self.active_snapshot()
        info = module.read_json(old / "runtime.json")
        metadata = old / "runtime.json"
        legacy = {key: info[key] for key in ("packageId", "noProxy")}
        metadata.write_text(json.dumps(legacy))
        rotated = {"username": "new", "password": "rotated"}
        self.runtime.credentials.write_text(json.dumps(rotated))
        candidate = self.runtime.prepare()

        def assert_old_wrapper_works():
            with mock.patch.object(module.os, "execvpe") as execute:
                self.runtime.with_proxy(["program"])
            self.assertEqual(
                execute.call_args.args[2]["http_proxy"],
                f"http://{info['username']}:{info['password']}@127.0.0.1:{info['listenPort']}",
            )

        assert_old_wrapper_works()
        with (
            mock.patch.object(
                self.runtime, "restart", side_effect=[module.Failure("failed"), None]
            ),
            self.assertRaisesRegex(module.Failure, "previous configuration is running"),
        ):
            self.runtime.apply(candidate)
        self.assertEqual(self.runtime.snapshot(), old)
        self.assertEqual(stat.S_IMODE(metadata.stat().st_mode), 0o600)
        assert_old_wrapper_works()

    def test_port_taken_after_prepare_leaves_running_snapshot_untouched(self):
        old = self.active_snapshot()
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.policy["listenPort"] = port
        self.policy["baseConfig"]["inbounds"][0]["listen_port"] = port
        candidate = self.runtime.prepare()
        with (
            socket.socket() as listener,
            mock.patch.object(self.runtime, "restart") as restart,
        ):
            listener.bind(("127.0.0.1", port))
            listener.listen()
            with mock.patch.object(self.runtime, "ready", return_value=False):
                with self.assertRaisesRegex(module.Failure, "Cannot bind"):
                    self.runtime.apply(candidate)
        self.assertEqual(self.runtime.snapshot(), old)
        restart.assert_not_called()

    def test_with_proxy_injects_credentials_from_runtime_json_only(self):
        snapshot = self.active_snapshot()
        # Removing config.json proves with_proxy only reads compact runtime.json.
        (snapshot / "config.json").unlink()
        info = module.read_json(snapshot / "runtime.json")
        command = ["program", "argument with spaces"]
        with (
            mock.patch.object(self.runtime, "service_active", return_value=True),
            mock.patch.object(module.os, "execvpe") as execute,
        ):
            self.runtime.with_proxy(command)
        executable, arguments, environment = execute.call_args.args
        self.assertEqual((executable, arguments), (command[0], command))
        self.assertIn(info["password"], environment["http_proxy"])
        self.assertTrue(environment["all_proxy"].startswith("socks5h://"))
        self.assertEqual(environment["no_proxy"], environment["NO_PROXY"])
        self.assertIn("internal", environment["no_proxy"])

        with (
            mock.patch.object(self.runtime, "service_active", return_value=False),
            mock.patch.object(module.os, "execvpe") as execute_blocked,
            self.assertRaises(module.Failure),
        ):
            self.runtime.with_proxy(["program"])
        execute_blocked.assert_not_called()

    def test_symlinked_home_ancestor_keeps_snapshot_references_valid(self):
        alias = self.root / "home-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.policy["stateDirectory"] = str(alias / "state")
        runtime = module.Runtime(self.policy)
        candidate = runtime.prepare()
        runtime.publish("current", candidate)
        self.assertEqual(runtime.snapshot(), candidate)


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
