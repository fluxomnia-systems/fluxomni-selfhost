"""Run a native CLI binary outside the source tree."""
import subprocess
import sys
import tempfile
from pathlib import Path

tool = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / ".env").write_text("FLUXOMNI_VERSION=edge\n")
    (root / "docker-compose.yml").write_text("services:\n  media-node: {}\n")
    for args in (["check-support"], ["self-update", "--help"], ["completion", "zsh"]):
        subprocess.run([tool, *args], cwd=root, env={"PATH": "/usr/bin:/bin"}, check=True, stdout=subprocess.DEVNULL)
