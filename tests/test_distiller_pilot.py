"""Exercise the public CLI in isolated copies, including a code mismatch."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Pilot(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            import json
            manifest = json.loads((ROOT / ".ai/distiller/manifest.json").read_text())
            paths = {path for topic in manifest["topics"].values() for path in topic["sources"]}
            paths.update({"scripts/distill-agent-context.py", ".ai/distiller/manifest.json"})
            for path in paths:
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, dest)
            def run(mode, expected=0):
                result = subprocess.run(
                    ["python3", str(root / "scripts/distill-agent-context.py"), mode],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, expected, result.stderr)
                return result
            run("check", 1)
            run("candidate")
            outputs = root / ".ai/distiller/candidates"
            before = {p.name: p.read_bytes() for p in outputs.iterdir()}
            run("candidate")
            self.assertEqual(before, {p.name: p.read_bytes() for p in outputs.iterdir()})
            run("check")
            run("promote")
            catalog_path = root / "docs/src/agent-context/manifest.json"
            catalog = json.loads(catalog_path.read_text())
            import hashlib
            for name, entry in catalog.items():
                text = (catalog_path.parent / entry["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(text).hexdigest(), entry["sha256"])
                self.assertNotRegex(text, rb"\]\([^)]*\.md(?:#[^)]*)?\)")
                self.assertNotIn(b"<video", text)
                self.assertNotIn(b"<source", text)
                self.assertNotIn(b"![", text)
                self.assertNotIn(b"This video", text)
            playlist = (catalog_path.parent / "playlist-management.txt").read_text()
            self.assertIn("Go-live readiness", playlist)
            self.assertIn("must be idle", playlist)
            self.assertIn("**Schedule** to set a start or **Edit**", playlist)
            self.assertIn("**Stinger settings** below the queue", playlist)
            route = (catalog_path.parent / "route-setup.txt").read_text()
            self.assertIn("encoder details still open by default", route)
            self.assertIn("Settings → General → This browser → Show encoder details after creating a route", route)
            self.assertIn("immediately in this browser only", route)
            self.assertIn("browser’s time zone in both the summary and the reopened form", playlist)
            self.assertIn("**Encoder setup**", route)
            self.assertIn("open the details manually", route)
            self.assertNotIn("even after you cancel an edit", playlist)
            self.assertIn("Copy Primary publish URL", route)
            self.assertNotIn("Read the **Route created** dialog", route)
            obs = (catalog_path.parent / "obs-desk.txt").read_text()
            self.assertIn("Settings → Connected apps", obs)
            self.assertNotIn("Operate → OBS Desk", obs)
            self.assertIn("4455", obs)
            self.assertIn("Stop streaming and recording", obs)
            index = (root / "docs/src/llms.txt").read_text()
            full = (root / "docs/src/llms-full.txt").read_text()
            first = (catalog_path.parent / "first-run.txt").read_text()
            for artifact in (first, full.split("# first-run\n", 1)[1].split("\n# ", 1)[0]):
                self.assertNotIn("Create the first named user in Settings.", artifact)
                self.assertNotIn("FLUXOMNI_VERSION=edge", artifact)
                self.assertIn("set the Admin password in the installer", artifact)
                self.assertIn("omit password options", artifact)
                self.assertIn("--admin-password-stdin", artifact)
                self.assertIn("An existing password Admin keeps its password", artifact)
                self.assertLess(artifact.index("the installer asks twice"),
                                artifact.index("## Create the first operator account"))
                self.assertIn("sign in as `admin`", artifact)
            for name in catalog:
                self.assertIn(f"(agent-context/{name}.txt)", index)
                self.assertIn(f"# {name}\n", full)
            access = (catalog_path.parent / "agent-access.txt").read_text()
            for artifact in (access, full):
                for guarantee in (
                    "Without browser OIDC, `/api/auth/login` accepts",
                    "cannot create a password session in that mode",
                    "MCP OAuth credentials work only at the configured MCP resource",
                    "cannot authorize ordinary GraphQL or WebSocket requests",
                    "does not provide an unattended GraphQL service-account credential",
                ):
                    self.assertIn(guarantee, artifact)
            self.assertIn("fluxomni_complete_link", full)
            self.assertIn("(agent-context/diagnostics.html#playlist-file-errors)", full)
            self.assertNotIn("](../", full)
            snapshot = catalog_path.read_bytes()
            run("promote")
            self.assertEqual(snapshot, catalog_path.read_bytes())
            doc = root / "docs/src/user-guide/obs-desk.md"
            doc.write_text(doc.read_text() + "\nPublic doc update.\n")
            self.assertIn("obs-desk", run("check", 1).stderr)
            run("candidate")
            self.assertEqual(before["first-run.md"], (outputs / "first-run.md").read_bytes())
            self.assertNotEqual(before["obs-desk.md"], (outputs / "obs-desk.md").read_bytes())
            schema = root / "docs/src/api/schema.graphql"
            original = schema.read_bytes()
            schema.write_bytes(original + b"\n# drift fixture\n")
            result = run("check", 1)
            self.assertIn("playlist-management: released schema hash mismatch", result.stderr)
            self.assertNotIn("obs-desk:", result.stderr)
            schema.write_bytes(original)
            run("check")
            installer = root / "install.sh"
            installer.write_text(installer.read_text().replace("saved_version:-latest", "saved_version:-edge"))
            self.assertIn("installer default contract changed", run("candidate", 1).stderr)
            self.assertEqual(before["first-run.md"], (outputs / "first-run.md").read_bytes())
            manifest = root / ".ai/distiller/manifest.json"
            manifest.write_text(manifest.read_text().replace("install.sh", "../secret"))
            self.assertIn("Binding rejected", run("check", 1).stderr)
