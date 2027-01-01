import http.client
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import collector
import run


class CollectorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        for root in collector.ROOTS:
            (self.base / root).mkdir()
        self.devices = dict.fromkeys(collector.ROOTS, self.base.stat().st_dev)

    def put(self, name):
        path = self.base / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"private-url" * 1000)
        return path.stat().st_blocks * 512

    def test_accounting(self):
        expected = {
            "relay": self.put("relay/protected_id"),
            "cache": self.put("cache/live_file"),
            "hls": self.put("hls/private/secret.ts")
            + self.put("hls/private/secret.m3u8"),
            "dvr": self.put("dvr/output/recording.flv"),
            "staging": self.put("cache/.transfers/random")
            + self.put("cache/.normalized-test.partial")
            + self.put("relay/.uploads/secret.part")
            + self.put("relay/.downloads/secret.part"),
        }
        self.put("relay/unknown.bin")
        self.put("hls/private/password.txt")
        self.put("relay/shared")
        os.link(self.base / "relay/shared", self.base / "cache/duplicate")
        (self.base / "cache/link").symlink_to(self.base / "relay/protected_id")
        (self.base / "dvr/link").symlink_to(self.base / "dvr/output")
        totals, assigned = collector.scan(self.base, self.devices)
        self.assertEqual(totals, expected)
        self.assertEqual(sum(assigned.values()), sum(expected.values()))
        with patch("collector.os.statvfs") as statvfs:
            fs = statvfs.return_value
            fs.f_blocks = sum(expected.values()) + 500
            fs.f_bfree, fs.f_bavail, fs.f_frsize = 200, 100, 1
            self.assertEqual(
                list(collector.disk_samples(self.base, self.devices, assigned)),
                [
                    'fluxomni_storage_available_bytes{filesystem="relay"} 100',
                    'fluxomni_storage_unknown_or_shared_bytes{filesystem="relay"} 300',
                ],
            )
            statvfs.assert_called_once()

    def test_standalone_omits_relay(self):
        roots = ("cache", "hls", "dvr")
        self.put("relay/protected_id")
        cache = self.put("cache/node_file")
        with (
            patch.object(collector, "ROOTS", roots),
            patch.object(collector, "CATEGORIES", (*roots, "staging")),
        ):
            totals, _ = collector.scan(self.base, {k: self.devices[k] for k in roots})
        self.assertNotIn("relay", totals)
        self.assertEqual(totals["cache"], cache)

    def test_oversize_scan(self):
        self.put("cache/secret")
        with patch.object(collector, "MAX_ENTRIES", 0), self.assertRaises(TimeoutError):
            collector.scan(self.base, self.devices)

    def test_scrape_only_reads_snapshot(self):
        with collector.Server(("127.0.0.1", 0), collector.Metrics) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                with patch("collector.os.scandir", side_effect=AssertionError):
                    for path, status in [
                        ("/metrics", 200),
                        ("/metrics?password=secret", 404),
                    ]:
                        conn = http.client.HTTPConnection(
                            "127.0.0.1", server.server_port, timeout=2
                        )
                        conn.request("GET", path)
                        response = conn.getresponse()
                        self.assertEqual(response.status, status)
                        self.assertEqual(
                            response.read(),
                            collector.snapshot if status == 200 else b"",
                        )
                        conn.close()
            finally:
                server.shutdown()
                thread.join()

    def test_profile(self):
        package = Path(__file__).resolve().parent
        (self.base / "docker-compose.yml").write_bytes(
            (package.parent / "docker-compose.yml").read_bytes()
        )
        (self.base / ".env").write_text(
            "FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=private-token\n"
            "FLUXOMNI_RUNTIME_UID=1201\nFLUXOMNI_RUNTIME_GID=1202\nFLUXOMNI_VERSION=v26.4.2\n"
            "FLUXOMNI_CONTROL_PLANE_DATA_DIR=./control\nFLUXOMNI_MEDIA_NODE_DATA_DIR=./media\n"
        )
        for path in ["control/videos", "media/srs-http", "media/dvr"]:
            (self.base / path).mkdir(parents=True)

        def output(*args, **kwargs):
            return subprocess.check_output(args, cwd=self.base, text=True, **kwargs)

        base = json.loads(output("docker", "compose", "config", "--format", "json"))
        self.assertNotIn("collector", base["services"])
        env = {**os.environ, **run.settings(base)}
        self.assertFalse(
            output(
                "docker",
                "compose",
                "-f",
                package / "compose.yaml",
                "config",
                "--services",
                env=env,
            ).strip()
        )
        rendered = output(sys.executable, package / "run.py", "config")
        for value in [
            "127.0.0.1",
            "1201:1202",
            "media-node-cache",
            "control/videos",
            "media/srs-http",
            "media/dvr",
        ]:
            self.assertIn(value, rendered)
        for value in ["private-token", "docker.sock", "privileged:", "control-plane:"]:
            self.assertNotIn(value, rendered)
        self.assertEqual(rendered.count("read_only: true"), 8)
        for service in ["control-plane", "media-node"]:
            base["services"][service]["user"] = "0:0"
        with self.assertRaises(ValueError):
            run.settings(base)
