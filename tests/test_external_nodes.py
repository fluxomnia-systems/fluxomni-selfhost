"""Changing the control port of an existing install."""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


nodes = load("external-nodes")
capacity = load("capacity-upgrade")


class FakeHelper:
    """Keeps the real error type and fakes only the durable route state."""

    UpgradeError = capacity.UpgradeError

    def __init__(self):
        self.active_at = set()
        self.checks = 0

    def local_config(self, docker):
        return {"services": {"control-plane": {"image": "control:edge"}, "media-node": {}}}

    def require_mode(self, path, mode):
        assert mode == "drained"
        self.checks += 1
        if self.checks in self.active_at:
            raise self.UpgradeError("Disable all routes and wait for zero reservations before a drained upgrade")

    def preflight(self, docker, mode):
        self.require_mode("state.db", mode)
        return "state.db"


class FakeDocker:
    def __init__(self, certificate):
        self.certificate = certificate
        self.local_image = "sha256:one"
        self.fail_ready = False
        self.calls = []

    def run(self, *args, **_):
        if args[0] == "image":
            return json.dumps([{"Id": self.local_image}])
        return json.dumps([{"Image": "sha256:one"}])

    def compose(self, *args, **_):
        if args[0] == "ps":
            return "container-id"
        if args[0] == "exec":
            return self.certificate
        self.calls.append(args)
        return ""

    def api_ready(self, node):
        if self.fail_ready:
            raise capacity.UpgradeError("Control-plane admission API did not become ready")


@pytest.fixture
def install(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=control-plane",
         "-addext", "subjectAltName=DNS:control.example.com,IP:192.0.2.10", "-keyout", "key.pem", "-out", "cert.pem"],
        check=True, capture_output=True,
    )
    env = tmp_path / ".env"

    def write(host="control.example.com", port="127.0.0.1:50052"):
        env.write_text(f"FLUXOMNI_VERSION=edge\nFLUXOMNI_PUBLIC_HOST={host}\nFLUXOMNI_CONTROL_PLANE_RPC_PORT={port}\nKEEP=1\n")
        env.chmod(0o600)

    write()
    return env, write, FakeDocker((tmp_path / "cert.pem").read_text()), FakeHelper()


def port(env):
    return nodes.read_setting(env, nodes.SETTING)


# @lat: [[installation#External media nodes]]
def test_existing_install_opens_and_closes_the_port_with_the_running_image(install):
    env, _, docker, helper = install
    nodes.change(docker, helper, True)
    assert port(env) == "0.0.0.0:50052"
    assert "KEEP=1" in env.read_text() and "FLUXOMNI_VERSION=edge" in env.read_text()
    assert env.stat().st_mode & 0o777 == 0o600
    stop, up = docker.calls
    assert stop[0] == "stop" and stop[-1] == "control-plane"
    assert up[up.index("--pull") + 1] == "never" and up[-1] == "control-plane" and "--no-deps" in up
    nodes.change(docker, helper, False)
    assert port(env) == "127.0.0.1:50052"


@pytest.mark.parametrize("saved,enabled", [("0.0.0.0:50060", True), ("50052", True), ("10.0.0.5:50052", True), ("127.0.0.1:50052", False)])
def test_requested_state_that_is_already_saved_changes_nothing(install, saved, enabled):
    env, write, docker, helper = install
    write(port=saved)
    nodes.change(docker, helper, enabled)
    assert port(env) == saved and docker.calls == []


def test_active_routes_refuse_the_change_before_the_control_plane_stops(install):
    env, _, docker, helper = install
    helper.active_at = {1}
    with pytest.raises(capacity.UpgradeError):
        nodes.change(docker, helper, True)
    assert port(env) == "127.0.0.1:50052" and docker.calls == []


def test_route_started_during_the_stop_restores_the_control_plane(install):
    env, _, docker, helper = install
    helper.active_at = {2}
    with pytest.raises(capacity.UpgradeError):
        nodes.change(docker, helper, True)
    assert port(env) == "127.0.0.1:50052"
    assert [call[0] for call in docker.calls] == ["stop", "up"]


def test_failed_start_restores_the_saved_port(install):
    env, _, docker, helper = install
    docker.fail_ready = True
    with pytest.raises(capacity.UpgradeError):
        nodes.change(docker, helper, True)
    assert port(env) == "127.0.0.1:50052"
    assert [call[0] for call in docker.calls] == ["stop", "up", "up"]


@pytest.mark.parametrize("host,accepted", [("192.0.2.10", True), ("192.0.2.11", False), ("other.example.com", False), ("127.0.0.1", False)])
def test_certificate_must_cover_the_advertised_host(install, host, accepted):
    env, write, docker, helper = install
    write(host=host)
    if accepted:
        nodes.change(docker, helper, True)
        assert port(env) == "0.0.0.0:50052"
        return
    with pytest.raises(RuntimeError, match="certificate|PUBLIC_HOST"):
        nodes.change(docker, helper, True)
    assert docker.calls == []


def test_moved_image_tag_does_not_become_an_upgrade(install):
    env, _, docker, helper = install
    docker.local_image = "sha256:newer"
    with pytest.raises(RuntimeError, match="Upgrade the install first"):
        nodes.change(docker, helper, True)
    assert port(env) == "127.0.0.1:50052" and docker.calls == []
