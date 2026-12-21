"""Install a verified standalone CLI. This file also runs under host Python."""

import fcntl
import filecmp
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Trusted Ed25519 public key for CLI release manifests.
PUBLIC_KEY: str = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEA+7BNChcqlTos1cJmCLAxJTPm0i969O8r6CytZUUpSt8=
-----END PUBLIC KEY-----"""
REPO = "fluxomnia-systems/fluxomni-selfhost"
BOOTSTRAP = f"https://raw.githubusercontent.com/{REPO}/c38ac9386e00f3eeefc02c01f1dbcd74bda5ae50/scripts/fluxomnictl.py"
BOOTSTRAP_SHA256 = "0295ec4cc51fba05b41fdc4a555fdc95e5bcfb1ce8f290f434c4516ec2c9c054"
CHANNEL = f"https://raw.githubusercontent.com/{REPO}/main/cli/stable"
DOWNLOAD = f"https://github.com/{REPO}/releases/download"
ERRORS = (OSError, ValueError, subprocess.SubprocessError)


def download(url, output):
    subprocess.run(["curl", "-q", "--proto", "=https", "-fsSL", "--max-time", "180",
                    "--retry", "2", url, "-o", str(output)], check=True)


def version_tuple(version):
    if not re.fullmatch(r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        raise ValueError("expected a CLI version like v0.1.0")
    return tuple(map(int, version[1:].split(".")))


def fetch(stage, version, current):
    if not PUBLIC_KEY:
        raise ValueError("the CLI release key has not been configured")
    machine = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine())
    if not machine or platform.system() != "Linux":
        raise ValueError("standalone releases require Linux amd64 or arm64")
    if version is None:
        download(CHANNEL, stage / "stable")
        version = (stage / "stable").read_text().strip()
        if current and version_tuple(version) < version_tuple("v" + current):
            raise ValueError("use an explicit version for a downgrade")
    version_tuple(version)
    base = f"{DOWNLOAD}/cli-{version}"
    name = f"fluxomnictl-{version}-linux-{machine}"
    manifest = stage / "SHA256SUMS"
    signature = stage / "SHA256SUMS.sig"
    key = stage / "release.pem"
    key.write_text(PUBLIC_KEY)
    download(base + "/SHA256SUMS", manifest)
    download(base + "/SHA256SUMS.sig", signature)
    verified = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(key),
                               "-rawin", "-in", str(manifest), "-sigfile", str(signature)], check=False, capture_output=True)
    if verified.returncode:
        raise ValueError("CLI signature verification failed")
    artifact = stage / name
    download(base + "/" + name, artifact)
    with artifact.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if manifest.read_text().splitlines().count(f"{digest.hexdigest()}  {name}") != 1:
        raise ValueError("CLI checksum mismatch")
    artifact.chmod(0o755)
    if output(artifact, "--version").strip() != "fluxomnictl " + version[1:]:
        raise ValueError("CLI version mismatch")
    return artifact


def output(binary, *args):
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    return subprocess.check_output([str(binary), *map(str, args)], text=True, timeout=60, env=env)


def regular(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"refusing non-regular file {path}")
    if path.exists() and (path.stat().st_uid != os.geteuid() or path.stat().st_mode & 0o022):
        raise ValueError(f"unsafe ownership or permissions on {path}")


def completion_files(binary, prefix):
    bash = output(binary, "completion", "bash")
    with binary.open("rb") as stream:
        script = stream.read(2) == b"#!"
    if script:
        # The previous Python CLI only supports a sourceable Zsh script.
        zsh = "#compdef fluxomnictl\n" + output(binary, "completion", "zsh") + '_fluxomnictl "$@"\n'
    else:
        zsh = output(binary, "completion", "zsh-autoload")
    yield prefix / "share/bash-completion/completions/fluxomnictl", bash
    yield prefix / "share/zsh/site-functions/_fluxomnictl", zsh


def public_directory(path):
    # Server installs use 077 for secrets. Only new tool directories need 0755.
    mask = os.umask(0o022)
    try:
        path.mkdir(mode=0o755, parents=True, exist_ok=True)
    finally:
        os.umask(mask)


def write_completion(path, text):
    public_directory(path.parent)
    regular(path)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        staged.write_text(text)
        staged.chmod(0o644)
        os.replace(staged, path)


def replace(binary, installs, version=None, rollback=False, current=None):
    binary = binary.absolute()
    parent = binary.parent
    public_directory(parent)
    if parent.is_symlink() or parent.stat().st_uid != os.geteuid() or parent.stat().st_mode & 0o022:
        raise ValueError(f"unsafe CLI directory {parent}")
    previous = binary.with_name("fluxomnictl.previous")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp)
        fd = os.open(parent, os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            regular(binary)
            regular(previous)
            if rollback:
                if not previous.is_file():
                    raise ValueError("no previous CLI saved")
                candidate = stage / "restore"
                shutil.copyfile(previous, candidate)
                candidate.chmod(0o755)
            elif version == "bootstrap" and current is None:
                if binary.exists():
                    with binary.open("rb") as installed:
                        if installed.read(4) == b"\x7fELF":
                            raise ValueError("keep the installed binary until the first release")
                candidate = stage / "source"
                download(BOOTSTRAP, candidate)
                if hashlib.sha256(candidate.read_bytes()).hexdigest() != BOOTSTRAP_SHA256:
                    raise ValueError("bootstrap CLI checksum mismatch")
                candidate.chmod(0o755)
            else:
                candidate = fetch(stage, version, current)
            output(candidate, "--help")
            for root in installs:
                try:
                    output(candidate, "--dir", root, "check-support")
                except subprocess.CalledProcessError:
                    raise ValueError(f"unsupported installation at {root}. No files were changed") from None
            completions = list(completion_files(candidate, parent.parent))
            if binary.exists() and not filecmp.cmp(binary, candidate, shallow=False):
                saved = stage / "previous"
                shutil.copyfile(binary, saved)
                saved.chmod(0o755)
                os.replace(saved, previous)
            with candidate.open("rb") as stream:
                os.fsync(stream.fileno())
            os.replace(candidate, binary)
            os.fsync(fd)
            for path, text in completions:
                try:
                    write_completion(path, text)
                except ERRORS as error:
                    print(f"Warning: cannot install completion {path}: {error}", file=sys.stderr)
        finally:
            os.close(fd)
    print(f"Installed fluxomnictl to {binary}")


def install():
    try:
        replace(Path(sys.argv[1]), sys.argv[3:], version=Path(sys.argv[2]).read_text().strip())
    except ERRORS as exc:
        sys.exit(f"Error: {exc}. Check the installed CLI before retrying.")


if __name__ == "__main__":
    install()
