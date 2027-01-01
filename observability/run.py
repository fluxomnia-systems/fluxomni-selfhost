"""Manage a separate storage collector project from the full or node install."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
STATE = Path(".observability")
ASSETS = (
    "collector.py",
    "compose.yaml",
    "full.yaml",
    "media-node.yaml",
    "nginx.conf",
)


def settings(config):
    services = config["services"]
    node = services["media-node"]
    user = node["user"]
    if not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", user):
        raise ValueError("Expected non-root runtime IDs")

    def source(service, target, kind):
        (mount,) = [
            v for v in service["volumes"] if v["target"] == target and v["type"] == kind
        ]
        return mount["source"]

    root = "/app/fluxomni-data"
    media = Path(source(node, root, "bind"))
    paths = {"DVR_DIR": media / "dvr", "HLS_DIR": media / "srs-http"}
    values = {"COLLECTOR_USER": user, "INSTALL_TARGET": "media-node"}
    if "control-plane" in services:
        control = services["control-plane"]
        if user != control["user"]:
            raise ValueError("Expected matching runtime IDs")
        values["INSTALL_TARGET"] = "full"
        paths["RELAY_DIR"] = Path(source(control, root, "bind")) / "videos"
        cache = source(node, root + "/videos", "volume")
        values["CACHE_VOLUME"] = config["volumes"][cache]["name"]
    else:
        if any(v["target"] == root + "/videos" for v in node["volumes"]):
            raise ValueError("Unsupported standalone cache mount")
        paths["CACHE_DIR"] = media / "videos"
    if any(path.resolve() != path or not path.is_dir() for path in paths.values()):
        raise ValueError("Expected existing media directories without symlinks")
    return {**values, **{k: str(v) for k, v in paths.items()}}


def compose(docker, package, project, values, action):
    command = [*docker, "compose", "--env-file", "/dev/null", "-p", project]
    for part in ("compose", values["INSTALL_TARGET"]):
        command.extend(["-f", str(package / f"{part}.yaml")])
    command.extend(["--profile", "observability", action])
    if action == "up":
        command.extend(["-d", "--wait", "--wait-timeout", "60"])
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}
    allowed = {
        "INSTALL_TARGET",
        "COLLECTOR_USER",
        "RELAY_DIR",
        "CACHE_VOLUME",
        "CACHE_DIR",
        "HLS_DIR",
        "DVR_DIR",
    }
    if not values.keys() <= allowed or not re.fullmatch(
        r"[1-9][0-9]*:[1-9][0-9]*", values["COLLECTOR_USER"]
    ):
        raise ValueError("Unexpected monitoring settings")
    if docker[0] == "sudo":
        command.insert(1, "--preserve-env=" + ",".join(values))
    subprocess.run(command, env={**env, **values}, check=True)


def compose_digest(package):
    files = [package / name for name in ASSETS if name.endswith(".yaml")]
    if package.is_symlink() or any(f.is_symlink() or not f.is_file() for f in files):
        raise ValueError("Unsafe monitoring revision")
    return hashlib.sha256(
        b"".join(hashlib.sha256(f.read_bytes()).digest() for f in files)
    ).hexdigest()


def manage(args, docker):
    active = STATE / "active.json"
    if (
        STATE.is_symlink()
        or active.is_symlink()
        or (
            STATE.exists()
            and (STATE.stat().st_uid != os.geteuid() or STATE.stat().st_mode & 0o077)
        )
    ):
        raise ValueError("Unsafe collector state")
    previous = None
    if active.exists():
        previous = json.loads(active.read_text())
        if (
            not isinstance(previous, dict)
            or not re.fullmatch(r"tmp[a-z0-9_]+", previous["revision"])
            or not previous["project"].endswith("-observability")
            or previous["values"]["INSTALL_TARGET"] not in ("full", "media-node")
            or previous.get("compose_sha256")
            != compose_digest(STATE / previous["revision"])
        ):
            raise ValueError("Invalid collector state or Compose digest")

    def apply(record, action):
        compose(
            docker,
            STATE / record["revision"],
            record["project"],
            record["values"],
            action,
        )

    if args.action in ("off", "down") and (previous or args.action == "off"):
        if previous:
            if args.target and previous["values"]["INSTALL_TARGET"] != args.target:
                raise ValueError("Wrong installation target")
            apply(previous, "down")
            active.unlink()
            shutil.rmtree(STATE / previous["revision"], ignore_errors=True)
        return

    config = json.loads(
        subprocess.check_output([*docker, "compose", "config", "--format", "json"])
    )
    values = settings(config)
    project = config["name"] + "-observability"
    if args.action in ("config", "down"):
        compose(docker, PACKAGE, project, values, args.action)
        return
    if args.target and values["INSTALL_TARGET"] != args.target:
        raise ValueError("Wrong installation target")
    if previous and previous["project"] != project:
        raise ValueError("Disable the old collector before changing project names")
    if previous and previous["values"] == values:
        package = STATE / previous["revision"]
        if all(
            (package / name).read_bytes() == (PACKAGE / name).read_bytes()
            for name in ASSETS
        ):
            apply(previous, "up")
            return
    STATE.mkdir(mode=0o700, exist_ok=True)
    revision = Path(tempfile.mkdtemp(dir=STATE))
    record = {"project": project, "values": values, "revision": revision.name}
    for name in ASSETS:
        shutil.copyfile(PACKAGE / name, revision / name)
        (revision / name).chmod(0o644)
    record["compose_sha256"] = compose_digest(revision)
    pending = revision / "settings.json"
    fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(record, stream)
    # On first activation keep enough information to stop a partially started
    # project after interruption. An update keeps the old record until healthy.
    if not previous:
        pending.replace(active)
    try:
        apply(record, "up")
        if previous:
            pending.replace(active)
    except (OSError, subprocess.CalledProcessError):
        if previous:
            apply(previous, "up")
        else:
            apply(record, "down")
            active.unlink()
        shutil.rmtree(revision)
        raise
    if previous:
        shutil.rmtree(STATE / previous["revision"], ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["config", "up", "down", "on", "off"])
    parser.add_argument("--target", choices=["full", "media-node"])
    parser.add_argument("--sudo", action="store_true")
    args = parser.parse_args()
    try:
        docker = ["sudo", "docker"] if args.sudo else ["docker"]
        endpoint = subprocess.check_output(
            [*docker, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            text=True,
        ).strip()
        if os.getenv("DOCKER_HOST") or not endpoint.startswith("unix://"):
            raise ValueError("Use the local Docker daemon")
        fd = os.open(".", os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            manage(args, docker)
            if args.action in ("up", "on"):
                print("Local storage metrics: http://127.0.0.1:9817/metrics")
        finally:
            os.close(fd)
    except ValueError as error:
        raise SystemExit(f"Cannot configure observability. {error}") from None
    except (
        KeyError,
        TypeError,
        OSError,
        subprocess.CalledProcessError,
    ) as error:
        raise SystemExit(
            f"Cannot configure observability. Check the installation, Docker and local port 9817 ({type(error).__name__})."
        ) from None


if __name__ == "__main__":
    main()
