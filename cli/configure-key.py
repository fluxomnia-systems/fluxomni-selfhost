"""Embed the release public key for a production build or first promotion."""
import os
import subprocess
from pathlib import Path

key = os.environ["PUBLIC_KEY"].strip() + "\n"
if not key.startswith("-----BEGIN PUBLIC KEY-----"):
    raise SystemExit("Set CLI_PUBLIC_KEY to the Ed25519 public key PEM")
subprocess.run(["openssl", "pkey", "-pubin", "-noout"], input=key, text=True, check=True)
module = Path("scripts/cli_release.py")
text = module.read_text()
setting = "PUBLIC_KEY: str = " + repr(key)
if 'PUBLIC_KEY: str = ""' not in text and setting not in text.splitlines():
    raise SystemExit("Release key differs from the installer key")
module.write_text(text.replace('PUBLIC_KEY: str = ""', setting))
