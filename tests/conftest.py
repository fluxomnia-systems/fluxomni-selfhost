"""Signed local CLI assets for offline installer tests."""
import hashlib
import platform
import re
import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def cli_assets(tmp_path_factory):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    version = (scripts.parent / "cli/stable").read_text().strip()
    arch = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine()]
    name = f"fluxomnictl-{version}-linux-{arch}"
    script = f"""#!/usr/bin/env python3
import sys
sys.path.insert(0, {str(scripts)!r})
import fluxomnictl
fluxomnictl.VERSION = {version[1:]!r}
sys.exit(fluxomnictl.main())
""".encode()
    folder = tmp_path_factory.mktemp("signing")
    key = folder / "test.key"
    subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", key], check=True)
    public = subprocess.check_output(["openssl", "pkey", "-in", key, "-pubout"], text=True)
    helper = re.sub(r'PUBLIC_KEY: str = """.*?"""', lambda _: "PUBLIC_KEY = " + repr(public),
                    (scripts / "cli_release.py").read_text(), count=1, flags=re.DOTALL)
    manifest = folder / "SHA256SUMS"
    manifest.write_text(f"{hashlib.sha256(script).hexdigest()}  {name}\n")
    signature = subprocess.check_output(["openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin", "-in", manifest])
    return version, helper, {name: script, manifest.name: manifest.read_bytes(), "SHA256SUMS.sig": signature}
