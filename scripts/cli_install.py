"""Shared installation discovery and settings."""
import re
from pathlib import Path

HETZNER_REGIONS = ("hel1", "fsn1", "nbg1")
TARGETS = ("full", "media-node")
DEFAULT_FOLDERS = {"full": "fluxomni", "media-node": "fluxomni-media-node"}


class CtlError(Exception):
    """A safe, credential-free failure shown to the operator."""


def service_pattern(name):
    return re.compile(r"^[ \t]*[\"']?" + re.escape(name) + r"[\"']?[ \t]*:", re.MULTILINE)


CONTROL_PLANE = service_pattern("control-plane")
MEDIA_NODE = service_pattern("media-node")


def compose_text(path):
    """Read every regular Compose file in an install folder, ignoring bad ones."""
    texts = []
    for item in sorted(path.glob("*.yml")):
        if not (item.name.startswith(("docker-compose", "compose"))):
            continue
        try:
            if item.is_file() and not item.is_symlink():
                texts.append(item.read_text(errors="replace"))
        except OSError:
            continue
    return "\n".join(texts)


def install_target(path):
    """Return the target of an install folder, or None when it is not one.

    Reads all Compose files because the installer splits them into release,
    defaults, and overlay files. Needs a media-node service in every install.
    """
    path = Path(path)
    try:
        if not (path / ".env").is_file():
            return None
        text = compose_text(path)
    except OSError:
        return None
    if not MEDIA_NODE.search(text):
        return None
    return "full" if CONTROL_PLANE.search(text) else "media-node"


def read_env_value(path, key):
    """First KEY=value line, quotes removed, like the old doctor.sh."""
    value = ""
    try:
        for line in Path(path).read_text().splitlines():
            if line.startswith(key + "="):
                value = line.split("=", 1)[1].replace('"', "").replace("'", "")
    except OSError:
        pass
    return value


def storage_kind(root):
    if read_env_value(root / ".env", "FLUXOMNI_EXTERNAL_S3") == "1":
        return "External S3"
    if read_env_value(root / ".env", "FLUXOMNI_OBJECT_STORAGE_ENABLED") in ("1", "true"):
        return "Garage"
    return "Local"
