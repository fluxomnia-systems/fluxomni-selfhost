"""Test signed CLI updates with a disposable release key."""
import hashlib
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cli_release", ROOT / "scripts/cli_release.py")
assert spec and spec.loader
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@pytest.fixture
def signed(tmp_path, monkeypatch):
    key = tmp_path / "key"
    subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", key], check=True)
    public = subprocess.check_output(["openssl", "pkey", "-in", key, "-pubout"], text=True)
    monkeypatch.setattr(release, "PUBLIC_KEY", public)
    monkeypatch.setattr(release.platform, "machine", lambda: "x86_64")
    (tmp_path / "stable").write_text("v0.1.0")
    name = "fluxomnictl-v0.1.0-linux-amd64"
    tool = tmp_path / name
    tool.write_text("""#!/bin/sh
case "$1" in
  --version) echo 'fluxomnictl 0.1.0' ;;
  --dir) test -f "$2/allowed" ;;
  completion) echo "echo $2" ;;
esac
""")
    manifest = tmp_path / "SHA256SUMS"
    manifest.write_text(hashlib.sha256(tool.read_bytes()).hexdigest() + "  " + name + "\n")
    subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin", "-in", manifest,
                    "-out", tmp_path / "SHA256SUMS.sig"], check=True)

    def download(url, output):
        shutil.copyfile(tmp_path / url.rsplit("/", 1)[1], output)

    monkeypatch.setattr(release, "download", download)
    installed = tmp_path / "bin/fluxomnictl"
    installed.parent.mkdir(mode=0o755)
    installed.write_text("#!/bin/sh\necho legacy\n")
    installed.chmod(0o755)
    return installed, tool


# @lat: [[installation#CLI release verification]]
def test_signed_update_and_legacy_rollback(signed, tmp_path):
    installed, candidate = signed
    original = installed.read_bytes()
    release.replace(installed, [])
    assert installed.read_bytes() == candidate.read_bytes()
    assert (tmp_path / "share/bash-completion/completions/fluxomnictl").read_text() == "echo bash\n"
    assert (tmp_path / "share/zsh/site-functions/_fluxomnictl").is_file()
    release.replace(installed, [], version="v0.1.0")
    release.replace(installed, [], rollback=True)
    assert installed.read_bytes() == original
    assert installed.with_suffix(".previous").read_bytes() == candidate.read_bytes()


@pytest.mark.parametrize("failure", ["checksum", "signature", "compatibility", "older", "symlink", "pin"])
def test_failed_update_keeps_both_executables(signed, tmp_path, failure):
    installed, candidate = signed
    original = installed.read_bytes()
    backup = installed.with_suffix(".previous")
    backup.write_text("previous")
    backup.chmod(0o755)
    if failure == "checksum":
        candidate.write_text("bad")
    if failure == "signature":
        (tmp_path / "SHA256SUMS").write_text("bad")
    if failure == "symlink":
        installed.rename(tmp_path / "other")
        installed.symlink_to(tmp_path / "other")
    with pytest.raises(release.ERRORS):
        release.replace(installed, [tmp_path] if failure == "compatibility" else [],
                        version="../bad" if failure == "pin" else None,
                        current="0.2.0" if failure == "older" else None)
    assert installed.read_bytes() == original
    assert backup.read_text() == "previous"


def test_server_umask_keeps_new_completion_directories_traversable(tmp_path):
    import os

    existing = tmp_path / "share"
    existing.mkdir(mode=0o750)
    mode = existing.stat().st_mode
    path = existing / "bash-completion/completions/fluxomnictl"
    original = os.umask(0o077)
    try:
        release.write_completion(path, "complete")
        secret = tmp_path / "secret"
        secret.touch()
    finally:
        os.umask(original)
    assert existing.stat().st_mode == mode
    assert path.parent.stat().st_mode & 0o777 == 0o755
    assert path.parent.parent.stat().st_mode & 0o777 == 0o755
    assert path.stat().st_mode & 0o777 == 0o644
    assert secret.stat().st_mode & 0o777 == 0o600
