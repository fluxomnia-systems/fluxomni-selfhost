"""Run from the installed full stack directory. Never pass its .env into the collector."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path


def settings(config):
    control = config["services"]["control-plane"]
    node = config["services"]["media-node"]
    user = node["user"]
    if user != control["user"] or not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", user):
        raise ValueError("Expected matching non-root runtime IDs")

    def source(service, target, kind):
        (mount,) = [
            v for v in service["volumes"] if v["target"] == target and v["type"] == kind
        ]
        return mount["source"]

    root = "/app/fluxomni-data"
    relay = Path(source(control, root, "bind")) / "videos"
    media = Path(source(node, root, "bind"))
    cache = source(node, root + "/videos", "volume")
    paths = {
        "RELAY_DIR": relay,
        "DVR_DIR": media / "dvr",
        "HLS_DIR": media / "srs-http",
    }
    if any(path.is_symlink() or not path.is_dir() for path in paths.values()):
        raise ValueError("Expected existing media directories without symlinks")
    return dict(
        COLLECTOR_USER=user, CACHE_VOLUME=config["volumes"][cache]["name"], **paths
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["config", "up", "down"])
    action = parser.parse_args().action
    config = json.loads(
        subprocess.check_output(["docker", "compose", "config", "--format", "json"])
    )
    try:
        values = settings(config)
    except (KeyError, ValueError, TypeError):
        raise SystemExit(
            "Expected the standard full install with matching non-root IDs and media paths"
        )
    command = [
        "docker",
        "compose",
        "--env-file",
        "/dev/null",
        "-p",
        config["name"] + "-observability",
        "-f",
        str(Path(__file__).with_name("compose.yaml")),
        "--profile",
        "observability",
        action,
    ]
    if action == "up":
        command.extend(["-d", "--force-recreate"])
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}
    raise SystemExit(subprocess.call(command, env={**env, **values}))


if __name__ == "__main__":
    main()
