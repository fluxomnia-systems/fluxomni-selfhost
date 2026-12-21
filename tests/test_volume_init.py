"""Exercise the installer helper on a disposable Docker volume."""

import shutil
import subprocess
import uuid
from pathlib import Path

import pytest


# @lat: [[installation#Named volume initialization]]
def test_docker_volume_ownership_and_retry():
    if not shutil.which("docker") or subprocess.run(["docker", "info"], capture_output=True).returncode:
        pytest.skip("Docker daemon not reachable")

    runtime = (Path(__file__).parents[1] / "scripts/install-runtime.sh").read_text()
    helper = runtime[runtime.index("initialize_runtime_volume() {"):runtime.index("prepare_runtime_volumes() {")]
    image = next(line.strip().split()[0] for line in helper.splitlines() if line.strip().startswith("python:"))
    project = "fluxomni-test-" + uuid.uuid4().hex
    name = project + "_media-node-cache"
    command = 'set -euo pipefail\nDOCKER_CMD=(docker)\n' + helper + '\ninitialize_runtime_volume "$1"'

    def initialize(uid):
        return subprocess.run(
            ["bash", "-c", f"runtime_uid={uid}; runtime_gid=12002\n" + command, "test", name],
            capture_output=True, text=True,
        )

    def as_runtime(script):
        subprocess.run([
            "docker", "run", "--rm", "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "--user", "12001:12002", "--mount", f"type=volume,source={name},target=/volume,volume-nocopy",
            image, "sh", "-ec", script,
        ], check=True)

    subprocess.run([
        "docker", "volume", "create", "--label", f"com.docker.compose.project={project}",
        "--label", "com.docker.compose.volume=media-node-cache", name,
    ], check=True)
    try:
        first = initialize(12001)
        assert first.returncode == 0, first.stderr
        as_runtime('test "$(stat -c %u:%g:%a /volume)" = 12001:12002:700; echo preserved > /volume/probe')
        assert initialize(12001).returncode == 0
        refused = initialize(12003)
        assert refused.returncode != 0 and "migrate existing volume ownership" in refused.stderr
        as_runtime('test "$(cat /volume/probe)" = preserved')
    finally:
        subprocess.run(["docker", "volume", "rm", name], check=True)
