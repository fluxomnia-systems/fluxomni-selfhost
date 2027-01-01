"""Verify public commands select one release before installation starts."""

import base64
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW = "https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost"
STABLE_BUNDLE = "f4a0b3b0c72da80dd889ef4a51f637537dd89406"


@pytest.fixture
def launch(tmp_path):
    routes = {f"{RAW}/main/scripts/generated-version-map.sh": (ROOT / "scripts/generated-version-map.sh").read_text()}
    stub = tmp_path / "curl"
    stub.write_text(f"#!{sys.executable}\n" + '''
import base64, json, os, pathlib, sys
args = sys.argv[1:]
url = next(arg for arg in args if arg.startswith("https://"))
with open(os.environ["TEST_REQUESTS"], "a") as f:
    f.write(url + "\\n")
body = json.loads(pathlib.Path(os.environ["TEST_ROUTES"]).read_text()).get(url)
if body is None:
    if "-fsSL" in args:
        sys.exit(22)
    print("404", end="")
else:
    path = pathlib.Path(args[args.index("-o") + 1])
    if isinstance(body, dict):
        path.write_bytes(base64.b64decode(body["data"]))
    else:
        path.write_text(body)
    if "--write-out" in args:
        print("200", end="")
''')
    stub.chmod(0o755)
    destination = tmp_path / "install"
    route_file = tmp_path / "routes.json"
    requests = tmp_path / "requests.log"
    env = {key: value for key, value in os.environ.items() if not key.startswith(("FLUXOMNI_", "COMPOSE_"))}
    env.update(PATH=f"{tmp_path}:{env['PATH']}", HOME=str(tmp_path), TEST_ROUTES=str(route_file), TEST_REQUESTS=str(requests))

    def run(args=(), values=None):
        route_file.write_text(json.dumps(routes))
        return subprocess.run(["bash", str(ROOT / "install.sh"), *args], cwd=tmp_path,
                              env={**env, "FLUXOMNI_DIR": str(destination), **(values or {})},
                              capture_output=True, text=True, timeout=10)

    return routes, destination, requests, run


def child_script():
    return f'''#!/bin/bash
{sys.executable} - "$@" <<'PY'
import json, os, sys
print(json.dumps({{"version": os.environ["FLUXOMNI_VERSION"], "ref": os.environ.get("FLUXOMNI_SELFHOST_REF"), "args": sys.argv[1:]}}))
sys.exit(int(os.environ.get("TEST_CHILD_STATUS", "0")))
PY
'''


# @lat: [[installation#Public release selection tests]]
def test_default_and_saved_latest_use_the_stable_installer_and_preserve_channel(launch):
    routes, destination, _, run = launch
    routes[f"{RAW}/v26.4.2/scripts/install-runtime.sh"] = child_script()
    first = run()
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout) == {"version": "latest", "ref": "v26.4.2", "args": []}
    destination.mkdir()
    (destination / ".env").write_text("FLUXOMNI_VERSION=latest\n")
    routes[f"{RAW}/main/scripts/generated-version-map.sh"] = routes[f"{RAW}/main/scripts/generated-version-map.sh"].replace("'v26.4.2'", "'v26.4.3'", 1)
    routes[f"{RAW}/v26.4.3/scripts/install-runtime.sh"] = child_script()
    rerun = run()
    assert rerun.returncode == 0, rerun.stderr
    assert json.loads(rerun.stdout)["ref"] == "v26.4.3"


@pytest.mark.parametrize("target", ["full", "media-node"])
def test_saved_stable_pins_keep_historical_installer_for_fresh_and_repeat_runs(launch, target):
    routes, destination, _, run = launch
    routes[f"{RAW}/{STABLE_BUNDLE}/install.sh"] = child_script()
    first = run([target], {"FLUXOMNI_VERSION": "v26.3.2"})
    assert first.returncode == 0, first.stderr
    destination.mkdir()
    (destination / ".env").write_text("FLUXOMNI_VERSION=v26.3.2\n")
    repeated = run([target])
    assert repeated.returncode == 0, repeated.stderr
    assert json.loads(repeated.stdout) == {"version": "v26.3.2", "ref": STABLE_BUNDLE, "args": [target]}


@pytest.mark.parametrize("version,ref", [("edge", "main"), ("main", "main"), ("v26.4.0", "v26.4.0")])
def test_new_releases_forward_arguments_and_child_failure(launch, version, ref):
    routes, _, _, run = launch
    routes[f"{RAW}/{ref}/scripts/install-runtime.sh"] = child_script()
    args = ["--install-target", "full", "--capacity-upgrade", "drained"]
    result = run(args, {"FLUXOMNI_VERSION": version, "TEST_CHILD_STATUS": "7"})
    assert result.returncode == 7, result.stderr
    assert json.loads(result.stdout) == {"version": version, "ref": ref, "args": args}


def test_explicit_version_overrides_saved_pin_and_custom_ref_keeps_code_and_assets_together(launch):
    routes, destination, _, run = launch
    destination.mkdir()
    (destination / ".env").write_text("FLUXOMNI_VERSION=v26.3.2\n")
    routes[f"{RAW}/candidate/scripts/install-runtime.sh"] = child_script()
    result = run(["media-node"], {"FLUXOMNI_VERSION": "edge", "FLUXOMNI_SELFHOST_REF": "candidate"})
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["ref"] == "candidate"
    assert json.loads(result.stdout)["version"] == "edge"


@pytest.mark.parametrize("version", ["v26.3.2", "edge", "v26.4.0"])
def test_missing_installer_never_falls_back_to_main_or_changes_installation(launch, version):
    routes, destination, requests, run = launch
    routes[f"{RAW}/main/install.sh"] = child_script()
    result = run(values={"FLUXOMNI_VERSION": version})
    assert result.returncode != 0
    assert not destination.exists()
    assert f"{RAW}/main/install.sh" not in requests.read_text().splitlines()


def sync_module():
    spec = importlib.util.spec_from_file_location("release_sync", ROOT / "scripts/sync-release-from-fluxomni.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_alias_uses_the_same_historical_release_bundle(launch):
    routes, _, _, run = launch
    # Keep alias fallback coverage with a synthetic, installable bundle.
    routes[f"{RAW}/main/scripts/generated-version-map.sh"] = sync_module().render_version_map({
        "latestStable": "v99.1.1",
        "releases": {"v99.1.1": {"coreVersion": "v0.99.0", "installerPath": "install.sh"}},
    })
    routes[f"{RAW}/v0.99.0/install.sh"] = child_script()
    result = run(values={"FLUXOMNI_VERSION": "v99.1.1"})
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["ref"] == "v0.99.0"
    assert json.loads(result.stdout)["version"] == "v0.99.0"


def test_core_history_keeps_image_aliases_but_refuses_installer_before_download(launch):
    routes, destination, requests, run = launch
    sync = sync_module()
    existing = json.loads((ROOT / "docs/src/release-manifest.json").read_text())
    merged = sync.merge_manifest(existing, {"latestStable": existing["latestStable"], "releases": {}})
    version_map = sync.render_version_map(merged)
    url = f"{RAW}/main/scripts/generated-version-map.sh"
    routes[url] = version_map
    for public, entry in merged["archivedCoreReleases"].items():
        core = entry["coreVersion"]
        for version, alias in {(public, core), (core, public)}:
            lookup = subprocess.run(["bash", "-c", version_map + 'generated_public_release_alias "$1"', "_", version],
                                    capture_output=True, text=True, check=True)
            assert lookup.stdout.strip() == alias
            result = run(values={"FLUXOMNI_VERSION": version})
            assert result.returncode != 0 and "archived Core" in result.stderr
    assert set(requests.read_text().splitlines()) == {url}
    assert not destination.exists()


def test_custom_asset_root_requires_current_installer_without_version_map(launch):
    routes, _, requests, run = launch
    routes["https://assets.invalid/scripts/install-runtime.sh"] = child_script()
    result = run(values={"FLUXOMNI_REPO_RAW": "https://assets.invalid", "FLUXOMNI_SELFHOST_REF": "candidate"})
    assert result.returncode == 0, result.stderr
    assert requests.read_text().splitlines() == ["https://assets.invalid/scripts/install-runtime.sh"]


def test_help_needs_no_network_and_legacy_release_rejects_new_enrollment_before_mutation(launch):
    routes, destination, requests, run = launch
    assert run(["--help"]).returncode == 0
    assert not requests.exists()
    routes[f"{RAW}/{STABLE_BUNDLE}/install.sh"] = child_script()
    result = run(["media-node"], {"FLUXOMNI_VERSION": "v26.3.2", "FLUXOMNI_ENROLLMENT_CODE": "test-code"})
    assert result.returncode != 0
    assert not destination.exists()


def test_release_sync_preserves_old_installer_paths_and_new_releases_use_current_path():
    module = sync_module()
    existing = json.loads((ROOT / "docs/src/release-manifest.json").read_text())
    merged = module.merge_manifest(existing, {"latestStable": "v26.4.0", "releases": {
        "v26.3.2": {"coreVersion": "v26.3.2"}, "v26.4.0": {"coreVersion": "v26.4.0"}}})
    assert merged["releases"]["v26.3.2"]["installerPath"] == "install.sh"
    assert merged["releases"]["v26.3.2"]["installerBundleRef"] == STABLE_BUNDLE
    assert "installerBundleRef" not in merged["releases"]["v26.4.0"]
    assert merged["releases"]["v26.4.0"]["installerPath"] == "scripts/install-runtime.sh"
    assert module.render_version_map(existing) == (ROOT / "scripts/generated-version-map.sh").read_text()


# @lat: [[installation#Manual release pair tests]]
def test_manual_installation_inputs_match_the_declared_stable_bundle():
    manifest = json.loads((ROOT / "docs/src/release-manifest.json").read_text())
    release = manifest["releases"][manifest["latestStable"]]
    guide = (ROOT / "docs/src/getting-started/quick-start.md").read_text()
    block = next(block for block in re.findall(r"```bash\n(.*?)```", guide, re.S) if block.startswith("ASSET_REF="))
    assignments = "\n".join(line for line in block.splitlines() if line.startswith(("ASSET_REF=", "IMAGE_TAG=")))
    command = assignments + '\nprintf "%s\\n" "$ASSET_REF" "$IMAGE_TAG"'
    result = subprocess.run(["bash", "-euo", "pipefail", "-c", command], capture_output=True, text=True, check=True)
    assert result.stdout.splitlines() == [release.get("installerBundleRef", release["selfhostRef"]), release["coreVersion"]]


def test_launcher_help_matches_the_runtime_usage(launch):
    _, _, requests, run = launch
    result = run(["--help"])
    runtime = subprocess.run(["bash", str(ROOT / "scripts/install-runtime.sh"), "--help"], capture_output=True, text=True, timeout=10)
    assert result.returncode == runtime.returncode == 0
    # Monitoring belongs to the launcher. All shared help must still match exactly.
    launcher_only = """  install.sh <full|media-node> --observability <on|off>

Private storage metrics:
  - Off by default. Enable local storage metrics at http://127.0.0.1:9817/metrics.
  - Upgrades keep the current setting unless you explicitly change it.
  - Existing installs change only the monitoring project.
"""
    assert "--observability" not in runtime.stdout
    assert result.stdout.count(launcher_only) == 1
    assert result.stdout == runtime.stdout.replace("\nDefaults:\n", launcher_only + "\nDefaults:\n", 1)
    assert "fluxomnictl preparation" in result.stdout
    assert "--capacity-upgrade drained" in result.stdout
    assert not requests.exists()


@pytest.mark.parametrize("target", ["full", "media-node"])
@pytest.mark.parametrize("setting", ["on", "off"])
def test_stable_runtime_never_receives_observability(launch, target, setting):
    routes, _, _, run = launch
    routes[f"{RAW}/v26.4.2/scripts/install-runtime.sh"] = child_script()
    for name in ("run.py", "collector.py", "compose.yaml", "full.yaml", "media-node.yaml", "nginx.conf"):
        routes[f"{RAW}/main/observability/{name}"] = (ROOT / "observability" / name).read_text()

    # Stop after capturing the runtime arguments, before monitoring starts.
    result = run([target, "--observability", setting], {"TEST_CHILD_STATUS": "7"})
    assert result.returncode == 7, result.stderr
    assert json.loads(result.stdout) == {"version": "latest", "ref": "v26.4.2", "args": [target]}


def tools_routes(routes, cli_assets):
    version, helper, artifacts = cli_assets
    routes[f"{RAW}/main/scripts/cli_release.py"] = helper
    routes[f"{RAW}/main/cli/stable"] = version
    base = f"https://github.com/fluxomnia-systems/fluxomni-selfhost/releases/download/cli-{version}"
    for name, body in artifacts.items():
        routes[f"{base}/{name}"] = {"data": base64.b64encode(body).decode()}
    routes[f"{RAW}/main/doctor.sh"] = (ROOT / "doctor.sh").read_text()


def make_install(destination, version):
    destination.mkdir(parents=True)
    (destination / ".env").write_text(f"FLUXOMNI_VERSION={version}\n")
    (destination / "docker-compose.yml").write_text("services:\n  media-node: {}\n")
    (destination / "doctor.sh").write_text("old\n")


def test_tools_installs_the_tool_and_doctor_wrapper_without_touching_anything_else(launch, tmp_path, cli_assets):
    routes, destination, requests, run = launch
    tools_routes(routes, cli_assets)
    make_install(destination, "26.4.0")
    before = (destination / ".env").read_text()
    bin_dir = tmp_path / "bin"
    result = run(["tools"], {"FLUXOMNI_CTL_BIN_DIR": str(bin_dir)})
    assert result.returncode == 0, result.stderr
    assert subprocess.check_output([bin_dir / "fluxomnictl", "--dir", destination, "check-support"], text=True)
    assert os.access(bin_dir / "fluxomnictl", os.X_OK)
    assert (destination / "doctor.sh").read_text() == (ROOT / "doctor.sh").read_text()
    assert (destination / ".env").read_text() == before
    assert sorted(path.name for path in destination.iterdir()) == [".env", "docker-compose.yml", "doctor.sh"]
    assert any(url.endswith("/SHA256SUMS.sig") for url in requests.read_text().splitlines())
    assert "is not on PATH" in result.stderr


def test_tools_refuses_unsupported_versions_before_writing(launch, tmp_path, cli_assets):
    routes, destination, _, run = launch
    tools_routes(routes, cli_assets)
    make_install(destination, "v26.3.2")
    bin_dir = tmp_path / "bin"
    result = run(["tools"], {"FLUXOMNI_CTL_BIN_DIR": str(bin_dir)})
    assert result.returncode == 1
    assert "supports v26.4.0 and newer" in result.stderr and "No files were changed" in result.stderr
    assert not (bin_dir / "fluxomnictl").exists()
    assert (destination / "doctor.sh").read_text() == "old\n"


def test_tools_needs_an_install_and_no_extra_arguments(launch, tmp_path, cli_assets):
    routes, _, requests, run = launch
    tools_routes(routes, cli_assets)
    missing = run(["tools"], {"FLUXOMNI_CTL_BIN_DIR": str(tmp_path / "bin")})
    assert missing.returncode == 1 and "no existing install found" in missing.stderr
    extra = run(["tools", "full"])
    assert extra.returncode == 1 and '"tools" takes no other arguments' in extra.stderr
    assert not requests.exists()


def test_tools_downloads_nothing_changed_when_the_tool_is_not_published(launch, tmp_path):
    _, destination, _, run = launch
    make_install(destination, "26.4.0")
    result = run(["tools"], {"FLUXOMNI_CTL_BIN_DIR": str(tmp_path / "bin")})
    assert result.returncode == 1 and "cannot download fluxomnictl" in result.stderr
    assert not (tmp_path / "bin").exists()


def mode_child():
    return """#!/bin/bash
set -eu
mkdir -p "$FLUXOMNI_DIR"
echo FLUXOMNI_VERSION=edge > "$FLUXOMNI_DIR/.env"
echo "$FLUXOMNI_DIR"
"""


# @lat: [[installation#Installation mode coverage]]
@pytest.mark.parametrize("target,folder", [("full", "fluxomni"), ("media-node", "fluxomni-media-node")])
def test_unattended_personal_install_and_rerun(launch, tmp_path, target, folder):
    routes, _, _, run = launch
    routes[f"{RAW}/main/scripts/install-runtime.sh"] = mode_child()
    values = {"FLUXOMNI_DIR": "", "FLUXOMNI_VERSION": "edge"}
    result = run([target], values)
    assert result.returncode == 0, result.stderr
    path = tmp_path / folder
    assert (path / ".install-mode").read_text().strip() == "personal"
    assert (path / ".env").stat().st_mode & 0o077 == 0
    assert run([target], {"FLUXOMNI_DIR": ""}).returncode == 0
    assert run([target], {**values, "FLUXOMNI_INSTALL_MODE": "server"}).returncode != 0


def test_reject_invalid_mode_before_download(launch):
    _, destination, requests, run = launch
    result = run(values={"FLUXOMNI_INSTALL_MODE": "unknown"})
    assert result.returncode != 0
    assert not destination.exists()
    assert not requests.exists()


def test_existing_install_without_mode_keeps_its_directory(launch, tmp_path):
    routes, _, _, run = launch
    routes[f"{RAW}/main/scripts/install-runtime.sh"] = mode_child()
    old = tmp_path / "fluxomni"
    old.mkdir()
    (old / ".env").write_text("FLUXOMNI_VERSION=edge\n")
    result = run(values={"FLUXOMNI_DIR": ""})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(old)
    assert not (old / ".install-mode").exists()


def test_personal_install_uses_custom_directory(launch):
    routes, destination, _, run = launch
    routes[f"{RAW}/main/scripts/install-runtime.sh"] = mode_child()
    result = run(values={"FLUXOMNI_INSTALL_MODE": "personal", "FLUXOMNI_VERSION": "edge"})
    assert result.returncode == 0, result.stderr
    assert (destination / ".install-mode").read_text().strip() == "personal"


@pytest.mark.parametrize("target,folder", [("full", "fluxomni"), ("media-node", "fluxomni-media-node")])
def test_root_provisions_server_once_and_checks_account(launch, tmp_path, target, folder):
    routes, _, _, run = launch
    routes[f"{RAW}/main/scripts/install-runtime.sh"] = mode_child()
    # Simulate host administration. All files stay in the fixture directory.
    account = tmp_path / "account"
    script = tmp_path / "host"
    script.write_text("""#!/bin/bash
set -eu
case "${0##*/}" in
  id) if [ "$1" = -u ]; then echo 0; else echo "${TEST_GROUPS:-fluxomni}"; fi ;;
  stat) if [ "$2" = %u ]; then echo 0; else echo 755; fi ;;
  getent) cat "$HOME/account" ;;
  useradd)
    test ! -f "$HOME/account"
    echo "fluxomni:x:981:981:Fluxomni service:/nonexistent:$(command -v nologin)" > "$HOME/account"
    ;;
  install)
    echo "$*" >> "$HOME/created"
    shift 7
    mkdir -p "$@"
    ;;
esac
""")
    script.chmod(0o755)
    for name in ("id", "stat", "getent", "useradd", "install"):
        (tmp_path / name).symlink_to(script)
    directory = tmp_path / "opt" / folder
    if target == "full":
        storage = directory / "object-storage"
        storage.mkdir(parents=True, mode=0o700)
        config = storage / "external.env"
        config.touch(mode=0o600)
        extra = storage / "other"
        extra.touch()
        assert run([target], {"FLUXOMNI_DIR": str(directory), "FLUXOMNI_VERSION": "edge"}).returncode != 0
        extra.unlink()
    values = {"FLUXOMNI_DIR": str(directory), "FLUXOMNI_VERSION": "edge"}
    result = run([target], values)
    assert result.returncode == 0, result.stderr
    assert account.exists()
    assert (directory / ".install-mode").read_text().strip() == "server"
    assert (directory / ".env").stat().st_mode & 0o077 == 0
    created = (tmp_path / "created").read_text()
    assert "-o root -g fluxomni" in created
    assert "-o fluxomni -g fluxomni" in created
    assert run([target], values).returncode == 0
    assert (tmp_path / "created").read_text() == created
    assert run([target], {**values, "TEST_GROUPS": "fluxomni docker"}).returncode != 0


def test_tools_refuses_modified_binary(launch, tmp_path, cli_assets):
    routes, destination, _, run = launch
    tools_routes(routes, cli_assets)
    make_install(destination, "edge")
    url = next(url for url in routes if "/fluxomnictl-v" in url)
    routes[url] = "changed"
    target = tmp_path / "bin"
    result = run(["tools"], {"FLUXOMNI_CTL_BIN_DIR": str(target)})
    assert result.returncode != 0
    assert not (target / "fluxomnictl").exists()
    assert (destination / "doctor.sh").read_text() == "old\n"


def port_script():
    return """#!/bin/bash
printf '%s|%s' "${FLUXOMNI_CONTROL_PLANE_RPC_PORT:-unset}" "$*"
"""


# @lat: [[installation#External media nodes]]
@pytest.mark.parametrize("args,values,expected", [
    (["full"], {}, "unset|full"),
    (["full", "--external-nodes", "on"], {}, "0.0.0.0:50052|full"),
    (["--external-nodes", "on"], {"FLUXOMNI_CONTROL_PLANE_RPC_PORT": "127.0.0.1:50060"}, "0.0.0.0:50060|"),
    (["full", "--external-nodes", "off"], {}, "127.0.0.1:50052|full"),
])
def test_fresh_install_opens_the_control_port_only_with_the_option(launch, args, values, expected):
    routes, _, _, run = launch
    routes[f"{RAW}/v26.4.2/scripts/install-runtime.sh"] = port_script()
    result = run(args, values)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == expected


@pytest.mark.parametrize("docker_access,expected", [("direct", "docker"), ("sudo", "sudo docker"), ("none", None)])
def test_existing_install_changes_the_port_without_running_an_installer(launch, tmp_path, docker_access, expected):
    routes, destination, requests, run = launch
    for name, allowed in (("docker", docker_access == "direct"), ("sudo", docker_access == "sudo")):
        stub = tmp_path / name
        stub.write_text(f"#!/bin/sh\nexit {0 if allowed else 1}\n")
        stub.chmod(0o755)
    destination.mkdir()
    (destination / ".env").write_text("FLUXOMNI_VERSION=edge\n")
    routes[f"{RAW}/main/scripts/external-nodes.py"] = "import os, sys; print(os.getcwd(), sys.argv[1], *sys.argv[sys.argv.index('--docker') + 1:])"
    routes[f"{RAW}/main/scripts/capacity-upgrade.py"] = ""
    result = run(["full", "--external-nodes", "on"])
    if expected is None:
        assert result.returncode != 0
        assert not requests.exists()
        return
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"{destination.resolve()} on {expected}"
    assert "install-runtime.sh" not in requests.read_text()


@pytest.mark.parametrize("args", [["full", "--gpu"], ["full", "--gpu", "on"], ["full", "--gpu", "on", "--external-nodes", "on"]])
def test_gpu_option_needs_a_value_and_a_release_that_supports_it(launch, args):
    routes, _, _, run = launch
    routes[f"{RAW}/v26.4.1/scripts/install-runtime.sh"] = "echo started\n"
    result = run(args, {"FLUXOMNI_VERSION": "v26.4.1"})
    assert result.returncode != 0
    assert "started" not in result.stdout


@pytest.mark.parametrize("args,values", [
    (["media-node", "--external-nodes", "on"], {}),
    (["full", "--external-nodes"], {}),
    (["full", "--external-nodes", "on", "--capacity-upgrade", "drained"], {}),
    (["full", "--external-nodes", "on"], {"FLUXOMNI_PUBLIC_HOST": "127.0.0.1"}),
])
def test_invalid_external_nodes_requests_stop_before_an_installer_starts(launch, args, values):
    routes, _, _, run = launch
    routes[f"{RAW}/v26.4.2/scripts/install-runtime.sh"] = port_script()
    result = run(args, values)
    assert result.returncode != 0
    assert "|" not in result.stdout


def test_stable_forwards_offline_password_option(launch):
    routes, _, _, run = launch
    routes[f"{RAW}/v26.4.2/scripts/install-runtime.sh"] = child_script() + "# --admin-password-stdin\n"
    result = run(["full", "--admin-password-stdin"])
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"version": "latest", "ref": "v26.4.2", "args": ["full", "--admin-password-stdin"]}


def test_previous_release_rejects_unsupported_password_input_before_install(launch):
    routes, destination, _, run = launch
    routes[f"{RAW}/v26.4.1/scripts/install-runtime.sh"] = child_script()
    result = run(["full", "--admin-password-stdin"], {"FLUXOMNI_VERSION": "v26.4.1"})
    assert result.returncode != 0 and "does not support offline password" in result.stderr
    assert not destination.exists()


def test_piped_launcher_never_treats_script_as_password():
    result = subprocess.run(["bash", "-s", "--", "full", "--admin-password-stdin"],
                            input=(ROOT / "install.sh").read_text(), capture_output=True, text=True)
    assert result.returncode != 0 and "download install.sh" in result.stderr


def test_personal_mode_cannot_claim_unmarked_existing_install(launch):
    _, destination, requests, run = launch
    destination.mkdir()
    (destination / ".env").write_text("FLUXOMNI_VERSION=edge\n")
    (destination / ".install-pending").write_text("v1:full\n")
    result = run(["full"], {"FLUXOMNI_INSTALL_MODE": "personal"})
    assert result.returncode != 0 and "no saved mode" in result.stderr
    assert not requests.exists() and not (destination / ".install-mode").exists()


@pytest.mark.parametrize("target,maintenance", [
    ("full", ["drained"]),
    ("media-node", ["node", "--confirm-control-plane-ready"]),
])
def test_root_migration_accepts_launcher_tool_directory_only(launch, tmp_path, target, maintenance):
    routes, directory, requests, run = launch
    directory.mkdir()
    (directory / ".env").write_text("FLUXOMNI_VERSION=v26.4.1\n")
    (directory / "docker-compose.yml").touch()
    # Exercise the real launcher and runtime up to the ownership transfer.
    host = tmp_path / "host"
    host.write_text("""#!/bin/bash
case "${0##*/}" in
  id)
    case "$*" in
      -u) echo 0 ;;
      -un) echo root ;;
      "-Gn fluxomni") echo fluxomni ;;
      "-u fluxomni"|"-g fluxomni") echo 981 ;;
      *) exit 1 ;;
    esac ;;
  stat) if [ "$2" = %u ]; then echo 0; else echo 755; fi ;;
  getent) echo "fluxomni:x:981:981:Fluxomni service:/nonexistent:$(command -v nologin)" ;;
  docker)
    case "$*" in
      info) ;;
      "compose version --short") echo 2.40.3 ;;
      "context show") echo default ;;
      "context inspect "*) echo unix:///var/run/docker.sock ;;
      "compose --profile auto-update config --services") echo media-node ;;
      *) exit 1 ;;
    esac ;;
esac
""")
    host.chmod(0o755)
    for name in ("id", "stat", "getent", "docker", "nologin"):
        (tmp_path / name).symlink_to(host)
    base = f"{RAW}/main/scripts"
    routes[f"{base}/install-runtime.sh"] = (ROOT / "scripts/install-runtime.sh").read_text()
    routes[f"{base}/capacity-upgrade.py"] = "print('data/state.db')"
    routes[f"{base}/migrate-installation.py"] = """
import os, sys
from pathlib import Path
assert Path(os.environ["FLUXOMNI_CTL_BIN_DIR"]).name == "legacy-bin"
assert sys.argv[3:] == ["981", "981"]
print("migration reached", sys.argv[1])
sys.exit(42)
"""
    args = [target, "--capacity-upgrade", *maintenance]
    values = {"FLUXOMNI_VERSION": "edge", "TMPDIR": str(tmp_path)}
    result = run(args, values)
    assert result.returncode == 42, result.stdout + result.stderr
    assert f"migration reached {target}" in result.stdout
    blocked = run(args, {**values, "FLUXOMNI_MEDIA_NODE_IMAGE": "example.invalid/node"})
    assert blocked.returncode == 1 and "Unset FLUXOMNI_MEDIA_NODE_IMAGE" in blocked.stderr
    assert requests.read_text().count("migrate-installation.py") == 1
