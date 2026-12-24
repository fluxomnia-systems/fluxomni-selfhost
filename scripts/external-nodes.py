#!/usr/bin/env python3
"""Open or close the control port of an existing full install.

The tool changes one saved setting and recreates the control plane from the
image that already runs. It does not pull images or change the database schema.
"""

import argparse
import fcntl
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

SETTING = "FLUXOMNI_CONTROL_PLANE_RPC_PORT"
DEFAULT_PORT = "50052"
CERTIFICATE = "/run/fluxomni-control/server.crt"
LOCAL_ADDRESSES = ("127.0.0.1", "localhost", "[::1]")


def load_capacity_helper(path):
    spec = importlib.util.spec_from_file_location("capacity_upgrade", path)
    if spec is None or spec.loader is None:
        raise SystemExit("Error: cannot load the capacity helper.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_setting(path, key):
    value = ""
    for line in path.read_text().splitlines():
        if line.startswith(key + "="):
            value = line.split("=", 1)[1].strip().strip("\"'")
    return value


def split_binding(value):
    """Return the address and port of a Compose port binding. No address means all addresses."""
    address, _, port = (value or f"127.0.0.1:{DEFAULT_PORT}").rpartition(":")
    if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
        raise ValueError(f"{SETTING} must be a port or an address and port")
    return address, port


def is_external(value):
    return split_binding(value)[0] not in LOCAL_ADDRESSES


def write_setting(path, value):
    """Replace the setting and keep the file owner and mode."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise OSError(".env must be a regular file")
    lines = [line for line in path.read_text().splitlines() if not line.startswith(SETTING + "=")]
    descriptor, name = tempfile.mkstemp(prefix=".env.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w") as temporary:
            temporary.write("\n".join([*lines, f"{SETTING}={value}"]) + "\n")
        os.chmod(name, stat.S_IMODE(info.st_mode))
        if os.geteuid() == 0:
            os.chown(name, info.st_uid, info.st_gid)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def certificate_covers(certificate, host):
    check = "-verify_ip" if ":" in host or re.fullmatch(r"[0-9.]+", host) else "-verify_hostname"
    with tempfile.NamedTemporaryFile("w", suffix=".crt") as saved:
        saved.write(certificate)
        saved.flush()
        result = subprocess.run(
            ["openssl", "verify", "-CAfile", saved.name, "-partial_chain", "-purpose", "sslserver", check, host, saved.name],
            capture_output=True, check=False,
        )
    return result.returncode == 0


def running_container(docker):
    ids = docker.compose("ps", "--quiet", "control-plane").split()
    if len(ids) != 1:
        raise RuntimeError("Start the control plane before you change this setting")
    return json.loads(docker.run("inspect", ids[0]))[0]


def require_same_image(docker, container, config):
    """A moved tag, such as edge, must not turn this change into an upgrade."""
    configured = config["services"]["control-plane"]["image"]
    try:
        image = json.loads(docker.run("image", "inspect", configured))[0]["Id"]
    except Exception:  # noqa: BLE001 - every failure here means the image is not known locally
        image = None
    if image != container["Image"]:
        raise RuntimeError(
            "The saved image tag no longer points to the running image. Upgrade the install first, then retry"
        )


def recreate(docker):
    docker.compose(
        "up", "-d", "--no-deps", "--no-build", "--pull", "never", "--force-recreate", "control-plane", timeout=120,
    )


# @lat: [[installation#External media nodes]]
def change(docker, helper, enabled):
    env_file = Path(".env")
    saved = read_setting(env_file, SETTING)
    port = split_binding(saved)[1]
    host = read_setting(env_file, "FLUXOMNI_PUBLIC_HOST").strip("[]")
    container = running_container(docker)
    if enabled:
        if host in ("", "127.0.0.1", "localhost", "::1"):
            raise RuntimeError("Set FLUXOMNI_PUBLIC_HOST to an address the nodes can reach first")
        certificate = docker.compose("exec", "-T", "control-plane", "cat", CERTIFICATE)
        if not certificate_covers(certificate, host):
            raise RuntimeError(
                f"The control certificate does not cover {host}. Nodes would reject the connection. "
                "Use the host from the certificate as FLUXOMNI_PUBLIC_HOST, or replace the certificate. "
                "See the control certificate section in the troubleshooting guide"
            )
    if is_external(saved) == enabled:
        print(f"External media nodes are already {'on' if enabled else 'off'}. Nothing was changed.")
        return
    config = helper.local_config(docker)
    require_same_image(docker, container, config)
    node = config["services"]["media-node"].get("environment", {}).get("FLUXOMNI_MEDIA_NODE_ID", "media-node-1")
    print("This change restarts the control plane. All routes must be stopped first.")
    path = helper.preflight(docker, "drained")
    original = env_file.read_text()
    docker.compose("stop", "--timeout", "30", "control-plane")
    try:
        # A route can start between the first check and the stop.
        helper.require_mode(path, "drained")
        write_setting(env_file, f"{'0.0.0.0' if enabled else '127.0.0.1'}:{port}")
        recreate(docker)
        docker.api_ready(node)
    except BaseException:
        if env_file.read_text() != original:
            write_setting(env_file, saved or f"127.0.0.1:{port}")
        recreate(docker)
        raise
    if enabled:
        print(f"External media nodes are on. Nodes connect to https://{f'[{host}]' if ':' in host else host}:{port}.")
        print(f"Allow TCP port {port} in your firewall, only from the addresses of your nodes when possible.")
    else:
        print(f"External media nodes are off. Port {port} listens on localhost only. Remote nodes cannot connect.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", choices=["on", "off"])
    parser.add_argument("--capacity-helper", required=True)
    parser.add_argument("--docker", nargs="+", default=["docker"])
    args = parser.parse_args()
    helper = load_capacity_helper(args.capacity_helper)
    # Compose prefers shell values. The saved file must decide the result.
    os.environ.pop(SETTING, None)
    descriptor = os.open(".", os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        change(helper.Docker(args.docker, 90), helper, args.state == "on")
    except BlockingIOError:
        print("Error: another maintenance command is running.", file=sys.stderr)
        return 1
    except (helper.UpgradeError, RuntimeError, ValueError, KeyError, OSError) as error:
        print(f"Error: {error}. The saved setting was not changed.", file=sys.stderr)
        return 1
    finally:
        os.close(descriptor)
    return 0


if __name__ == "__main__":
    sys.exit(main())
