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
            for path in [
                "scripts/distill-agent-context.py", "install.sh",
                "scripts/generated-version-map.sh", "docs/src/release-manifest.json",
                "docs/src/getting-started/quick-start.md",
                "docs/src/user-guide/obs-desk.md",
                ".ai/distiller/manifest.json",
            ]:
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
            doc = root / "docs/src/user-guide/obs-desk.md"
            doc.write_text(doc.read_text() + "\nPublic doc update.\n")
            self.assertIn("obs-desk", run("check", 1).stderr)
            run("candidate")
            self.assertEqual(before["first-run.md"], (outputs / "first-run.md").read_bytes())
            self.assertNotEqual(before["obs-desk.md"], (outputs / "obs-desk.md").read_bytes())
            installer = root / "install.sh"
            installer.write_text(installer.read_text().replace("saved_version:-latest", "saved_version:-edge"))
            self.assertIn("installer default contract changed", run("candidate", 1).stderr)
            self.assertEqual(before["first-run.md"], (outputs / "first-run.md").read_bytes())
            manifest = root / ".ai/distiller/manifest.json"
            manifest.write_text(manifest.read_text().replace("install.sh", "../secret"))
            self.assertIn("Binding rejected", run("check", 1).stderr)
