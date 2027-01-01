"""Execute the installer with local assets and a simulated Docker lifecycle.

Compose rendering uses the real CLI; no Docker daemon or network is needed.
"""

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def installation(tmp_path, cli_assets):
    assets = tmp_path / "assets"
    shutil.copytree(ROOT, assets, ignore=shutil.ignore_patterns(".git", "book", "docs", "screenshots", "tests", ".venv", "__pycache__", ".pytest_cache"))
    version, helper, artifacts = cli_assets
    (assets / "scripts/cli_release.py").write_text(helper)
    for name, body in artifacts.items():
        (assets / name).write_bytes(body)
    (assets / "stable").write_text(version)
    commands = tmp_path / "bin"
    commands.mkdir()
    stub = commands / "stub"
    stub.write_text(f"#!{sys.executable}\n" + r'''
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

name, args = Path(sys.argv[0]).name, sys.argv[1:]
if name == "curl":
    if os.environ.get("TEST_OFFLINE"):
        Path(os.environ["TEST_ASSETS"]).parent.joinpath("unexpected-download").touch()
        sys.exit(22)
    url = next(arg for arg in args if arg.startswith("https://"))
    if url == "https://app.fluxomni.io/.well-known/fluxomni-gateway.json":
        with (Path(os.environ["TEST_ASSETS"]).parent / "discoveries").open("a") as log:
            print("GET", file=log)
        assert args[0] == "-q" and not {"-L", "--location", "-k"} & set(args)
        response = os.environ.get("TEST_DISCOVERY")
        if not response:
            sys.exit(22)
        print(response + "\n200", end="")
        sys.exit(0)
    if "--no-alpn" in args:
        blocked = os.environ.get("TEST_CONTROL_PORT_STATUS")
        print("0.000000" if blocked else "0.012345", end="")
        sys.exit(int(blocked or 0))
    if "--request" in args and args[args.index("--request") + 1] == "POST":
        payload = json.load(sys.stdin)
        ledger = Path(os.environ["TEST_ASSETS"]).parent / "enrollment.jsonl"
        with ledger.open("a") as log:
            log.write(json.dumps({"nodeId": payload["nodeId"], "credentialHash": payload["credentialHash"], "tls": args}) + "\n")
        if os.environ.get("TEST_ENROLLMENT_FAIL"):
            print("400", end="")
            sys.exit(0)
        authority = ledger.with_name("authority.json")
        saved = json.loads(authority.read_text()) if authority.exists() else {}
        saved[payload["nodeId"]] = payload["credentialHash"]
        authority.write_text(json.dumps(saved))
        if os.environ.get("TEST_ENROLLMENT_LOST_RESPONSE"):
            sys.exit(28)
        if "--output" not in args:
            print('{"replaced":true}\n200', end="")
            sys.exit(0)
        Path(args[args.index("--output") + 1]).write_text('{"enrolled":true}')
        print("200", end="")
        sys.exit(0)
    if os.environ.get("TEST_STRICT_CAPACITY_SOURCE") and url.endswith("/scripts/capacity-upgrade.py"):
        if not url.startswith(os.environ.get("TEST_CAPACITY_HELPER_ROOT", os.environ["FLUXOMNI_REPO_RAW"]) + "/"):
            sys.exit(22)
    relative = "scripts/" + url.rsplit("/", 1)[1] if "/scripts/" in url else url.rsplit("/", 1)[1]
    if "/observability/" in url:
        relative = "observability/" + url.rsplit("/", 1)[1]
    source = Path(os.environ["TEST_ASSETS"]) / relative
    if not source.exists():
        if "--write-out" in args:
            print("404", end="")
            sys.exit(0)
        sys.exit(22)
    shutil.copyfile(source, args[args.index("-o") + 1])
    if "--write-out" in args:
        print("200", end="")
elif name == "python3":
    if args[:1] == ["-c"] and "cgroup.subtree_control" in args[1]:
        print(os.environ.get("TEST_SUBTREE_CONTROL", "cpu memory pids"))
        sys.exit(0)
    if len(args) > 1 and Path(args[0]).name == "preparation-cgroup.py" and args[1] in ("install", "disable"):
        with open(Path(os.environ["TEST_ASSETS"]).parent / "preparation.jsonl", "a") as log:
            log.write(json.dumps(args[1:]) + "\n")
        if os.environ.get("TEST_PROVISION_FAIL"):
            sys.exit(1)
        key = hashlib.sha256(str(Path(args[2]).resolve()).encode()).hexdigest()[:24]
        print("/sys/fs/cgroup/fluxomni" + key + ".slice/budget/workers")
    else:
        sys.exit(subprocess.run([sys.executable, *args]).returncode)
elif name == "uname":
    if "-r" in args:
        print(os.environ.get("TEST_KERNEL_RELEASE", "6.8.0"))
    else:
        print(os.environ.get("TEST_HOST_OS", "Linux"))
elif name == "stat":
    print(os.environ.get("TEST_CGROUP_FS", "cgroup2fs"))
elif name == "hostname":
    print("127.0.0.1")
elif name == "nc":
    with (Path(os.environ["TEST_ASSETS"]).parent / "connectivity.jsonl").open("a") as log:
        log.write(json.dumps(args) + "\n")
elif name == "sudo":
    forwarded = args[1:] if args[:1] == ["-n"] else args
    sys.exit(subprocess.run(forwarded).returncode)
elif name in ("apt-get", "ufw", "firewall-cmd", "systemctl"):
    if name == "systemctl" and os.environ.get("TEST_SYSTEMCTL_FAIL"):
        sys.exit(1)
    with open(Path(os.environ["TEST_ASSETS"]).parent / "firewall.jsonl", "a") as log:
        log.write(json.dumps([name, *args]) + "\n")
elif name == "docker":
    with open(Path(os.environ["TEST_ASSETS"]).parent / "docker.jsonl", "a") as log:
        # Keep payloads out of this sequence ledger; tests inspect service order.
        log.write(json.dumps(args[:4] if args[:2] == ["compose", "exec"] else args) + "\n")
    if args[:2] == ["compose", "--env-file"] and "observability" in args:
        if args[-1] == "down":
            if Path("fail-stop").exists():
                sys.exit(1)
            sys.exit(subprocess.run([os.environ["REAL_DOCKER"], *args[:-1], "config", "--quiet"]).returncode)
        failure = Path("fail-metrics-once")
        if failure.exists():
            failure.unlink()
            sys.exit(1)
        prefix = args[:args.index("up")]
        rendered = subprocess.check_output([os.environ["REAL_DOCKER"], *prefix, "config", "--format", "json"])
        Path("metrics.json").write_bytes(rendered)
        sys.exit(0)
    original_args = args
    if args[:3] == ["compose", "--profile", "auto-update"]:
        args = ["compose", *args[3:]]
    version_fixture = Path(os.environ["TEST_ASSETS"]) / "compose-version.txt"
    if args == ["compose", "version", "--short"] and version_fixture.exists():
        print(version_fixture.read_text())
        sys.exit(0)
    if args[:2] == ["compose", "ps"]:
        states = json.loads(Path("states.json").read_text()) if Path("states.json").exists() else {}
        names = [args[-1]] if args[-1] in states else (list(states) if args[-1] == "--quiet" else [])
        print("\n".join(names))
        sys.exit(0)
    if args[:2] == ["compose", "stop"]:
        states = json.loads(Path("states.json").read_text()) if Path("states.json").exists() else {}
        names = args[4:] or list(states)
        for service in names:
            if service in states:
                states[service] = False
        Path("states.json").write_text(json.dumps(states))
        sys.exit(0)
    if args[:2] == ["compose", "start"]:
        states = json.loads(Path("states.json").read_text())
        states[args[-1]] = True
        Path("states.json").write_text(json.dumps(states))
        sys.exit(0)
    if args[:2] in (["compose", "config"], ["compose", "version"]):
        sys.exit(subprocess.run([os.environ["REAL_DOCKER"], *original_args]).returncode)
    if args == ["info"] or args[:2] == ["compose", "pull"]:
        if args[:2] == ["compose", "pull"] and os.environ.get("TEST_PULL_FAIL"):
            sys.exit(1)
    elif args[:2] == ["info", "--format"]:
        fmt = args[2] if len(args) > 2 else ""
        if "OperatingSystem" in fmt:
            print(os.environ.get("TEST_DOCKER_OS", "Docker Engine"))
        else:
            print(os.environ.get("TEST_DOCKER_INFO", '2 systemd ["name=seccomp"]'))
    elif args[:2] == ["context", "show"]:
        print("default")
    elif args[:2] == ["context", "inspect"]:
        print(os.environ.get("TEST_DOCKER_ENDPOINT", "unix:///var/run/docker.sock"))
    elif args[:2] == ["volume", "inspect"]:
        name = args[2]
        # Docker Desktop paths exist only inside its VM.
        path = Path("/unavailable/volumes") / name / "_data"
        project, key = name.split("_", 1)
        print(json.dumps([{"Name": name, "Mountpoint": str(path), "Driver": "local",
                           "Labels": {"com.docker.compose.project": project, "com.docker.compose.volume": key}}]))
    elif args[:4] == ["run", "--rm", "--gpus", "all"]:
        assert "--mount" not in args and "-v" not in args
        sys.exit(1 if os.environ.get("TEST_GPU_FAIL") else 0)
    elif args[0] == "run":
        assert args[args.index("--network") + 1] == "none"
        assert "--rm" in args and "--read-only" in args
        assert args[args.index("--user") + 1] == "0:0"
        assert args[args.index("--cap-drop") + 1] == "ALL"
        assert args[args.index("--cap-add") + 1] == "CHOWN"
        assert args[args.index("--security-opt") + 1] == "no-new-privileges:true"
        assert args.count("--mount") == 1 and "-v" not in args and "--volume" not in args
        assert args[args.index("--mount") + 1].endswith(",target=/volume,volume-nocopy")
        assert "--privileged" not in args and not any("docker.sock" in a for a in args)
    elif args[:2] == ["compose", "run"] and "--entrypoint" in args:
        if "/usr/local/bin/fluxomni-primary" in args:
            assert args[:8] == ["compose", "run", "--rm", "--no-deps", "-T", "--entrypoint",
                                "/usr/local/bin/fluxomni-primary", "control-plane"]
            capability = os.getenv("TEST_AUTH", "legacy")
            if args[8:] == ["--help"]:
                if capability == "failed":
                    sys.exit(1)
                print("Usage: fluxomni-primary [OPTIONS] [COMMAND]\n\nCommands:")
                print("  config  Configure" if capability == "unknown" else "  auth  Manage access")
                if capability != "legacy":
                    print("  deployment-check  Check deployment")
                print("  help  Print help\n\nOptions:\n  -h, --help  Print help")
            elif args[8:] == ["auth", "--help"]:
                assert capability != "unknown"
                print("Usage: fluxomni-primary auth <COMMAND>\n\nCommands:")
                if capability == "unknown-auth":
                    print("  config  Configure")
                else:
                    if capability == "supported":
                        print("  bootstrap-password  Create password")
                    print("  bootstrap-admin  Create admin")
                    if capability != "incomplete":
                        print("  recover-admin  Recover admin")
                if capability == "truncated":
                    print("  help  Print help\n\nOptions:")
                    sys.exit(0)
                print("  help  Print help\n\nOptions:\n  -h, --help  Print help")
            else:
                assert capability == "supported"
                assert args[8:10] == ["auth", "bootstrap-password"]
                db = Path("data/state.db")
                assert db.exists() and not Path("started.json").exists()
                if args[10:] == ["--check"]:
                    if not db.stat().st_size:
                        with sqlite3.connect(db) as connection:
                            connection.execute("CREATE TABLE users(hash TEXT)")
                    sys.exit(int(os.getenv("TEST_CHECK", "20")))
                assert args[10:] == ["--password-stdin"]
                data = sys.stdin.buffer.read()
                assert data not in os.environb.values() or not data
                if data:
                    print(data.decode(), file=sys.stderr)  # Simulate noisy Docker diagnostics.
                if len(data.strip()) < 6 or len(data) > 4098:
                    sys.exit(12)
                if os.getenv("TEST_CREATE"):
                    sys.exit(int(os.environ["TEST_CREATE"]))
                with sqlite3.connect(db) as connection:
                    connection.execute("INSERT INTO users VALUES(?)", (hashlib.sha256(data).hexdigest(),))
        sys.exit(0)
    elif args[:4] == ["compose", "run", "--rm", "--no-deps"] and args[4:] in (["control-init"], ["garage-init"]):
        if args[-1] == "garage-init" and not json.loads(Path("states.json").read_text()).get("garage"):
            sys.exit(1)
    elif args[:2] == ["compose", "up"] or args[:2] == ["compose", "-f"]:
        if os.environ.get("TEST_START_FAIL"):
            sys.exit(1)
        options = args[:3] if args[1] == "-f" else ["compose"]
        rendered = subprocess.check_output([os.environ["REAL_DOCKER"], *options, "config", "--format", "json"], text=True)
        config = json.loads(rendered)
        states = json.loads(Path("states.json").read_text()) if Path("states.json").exists() else {}
        selected = args[args.index("--force-recreate") + 1:] if "--force-recreate" in args else (args[4:] if "--no-deps" in args else list(config["services"]))
        if args[:4] == ["compose", "up", "-d", "--wait"]:
            selected = args[4:]
        if not selected:
            selected = list(config["services"])
        for service in selected:
            states[service] = True
            Path(service + ".json").write_text(json.dumps(config["services"][service]))
        Path("states.json").write_text(json.dumps(states))
        Path("started.json").write_text(rendered)
        if "control-plane" in selected:
            service = config["services"]["control-plane"]
            root = next(v["source"] for v in service["volumes"] if v["target"] == "/app/fluxomni-data")
            Path(root).mkdir(parents=True, exist_ok=True)
            db = Path(root) / "state.db"
            with sqlite3.connect(db) as connection:
                connection.execute("CREATE TABLE IF NOT EXISTS assignment_snapshots(assignment_snapshot_id TEXT, snapshot_key TEXT, payload TEXT)")
                connection.execute("CREATE TABLE IF NOT EXISTS restreams(payload TEXT)")
                row = connection.execute("SELECT payload FROM assignment_snapshots").fetchone()
                snapshot = json.loads(row[0]) if row else {"capacity_initialized": True}
                if not os.environ.get("TEST_CAPACITY_INITIALIZATION_FAIL") and not os.environ.get("TEST_CAPACITY_UNSUPPORTED"):
                    snapshot["capacity_initialized"] = True
                connection.execute("DELETE FROM assignment_snapshots")
                connection.execute("INSERT INTO assignment_snapshots VALUES('current','current',?)", (json.dumps(snapshot),))
    elif args[:2] == ["compose", "exec"]:
        if args[3] == "control-plane":
            if os.environ.get("TEST_CAPACITY_API_FAIL") or os.environ.get("TEST_CAPACITY_UNSUPPORTED"):
                print('{"errors":[{"message":"unavailable"}]}')
            elif args[4:6] == ["fluxomni-control-plane", "deployment-check"]:
                control = json.loads(Path("control-plane.json").read_text())
                assert control["environment"]["FLUXOMNI_DEPLOY_OPS_SOCKET"] == "/run/fluxomni-deploy/ops.sock"
                request = json.loads(args[6])
                assert request["op"] in ("ready", "node")
                print(json.dumps({"version": 1} if request["op"] == "ready" else {"id": request["node"]}))
            else:
                assert args[4] == "curl" and args[-1].endswith("/api/auth/status")
                print('{"authRequired":false}')
            sys.exit(0)
        assert args[2:6] == ["-T", "media-node", "sh", "-c"]
        if "root=$FLUXOMNI_PREPARATION_CGROUP_ROOT" in args[6]:
            sys.exit(1 if os.environ.get("TEST_ENFORCEMENT_FAIL") else 0)
        # Run the real readiness predicate with the effective Compose soft limit.
        config = json.loads(Path("started.json").read_text())
        limit = config["services"]["media-node"]["ulimits"]["nofile"]["soft"]
        script = 'ulimit() { printf "%s\\n" "$TEST_LIMIT"; }; ' + args[6]
        sys.exit(subprocess.run(["sh", "-c", script], env={**os.environ, "TEST_LIMIT": str(limit)}).returncode)
    elif args[0] == "inspect" and len(args) == 2:
        service = json.loads(Path(args[1] + ".json").read_text())
        states = json.loads(Path("states.json").read_text())
        print(json.dumps([{"Config": {"Env": [k + "=" + str(v) for k, v in service["environment"].items()], "Cmd": []}, "Mounts": [{"Type": v["type"], "Source": v["source"], "Destination": v["target"], "RW": not v.get("read_only", False)} for v in service.get("volumes", [])], "State": {"Running": states[args[1]]}}]))
    elif args[0] == "inspect":
        print("2026-10-04T00:00:00Z" if "StartedAt" in args[2] else "healthy")
    elif args[0] == "logs":
        credential = Path("node-secrets/credential")
        if credential.exists():
            authority = Path(os.environ["TEST_ASSETS"]).parent / "authority.json"
            saved = json.loads(authority.read_text()) if authority.exists() else {}
            digest = hashlib.sha256(credential.read_bytes().strip()).hexdigest()
            assert digest in saved.values(), "control authority rejected the saved credential"
            assert "--since" in args
        if os.environ.get("TEST_HLS_ROOT_CHANGED"):
            print("Error: HLS ownership ledger belongs to a different storage root")
            sys.exit(0)
        print("Registered media node with control plane")
        if os.environ.get("TEST_ISOLATION_UNAVAILABLE"):
            print("Preparation isolation unavailable")
        elif not os.environ.get("TEST_UNSUPPORTED_IMAGE"):
            print("Preparation isolation enforced")
    else:
        raise AssertionError(args)
else:
    raise AssertionError(name)
''')
    stub.chmod(0o755)
    for name in ("docker", "curl", "hostname", "nc", "sudo", "apt-get", "ufw", "firewall-cmd", "systemctl", "python3", "uname", "stat"):
        (commands / name).symlink_to(stub)
    destination = tmp_path / "installation"
    env = {
        **{key: value for key, value in os.environ.items() if not key.startswith(("FLUXOMNI_", "COMPOSE_"))},
        "PATH": f"{commands}:{os.environ['PATH']}",
        "REAL_DOCKER": shutil.which("docker"),
        "TEST_ASSETS": str(assets),
        "FLUXOMNI_REPO_RAW": "https://assets.invalid/v26.3.2",
        "FLUXOMNI_DIR": str(destination),
        "FLUXOMNI_CTL_BIN_DIR": str(tmp_path / "ctl-bin"),
        "FLUXOMNI_VERSION": "v26.3.2",
        "FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT": "https://127.0.0.1:50052",
        "FLUXOMNI_ENROLLMENT_URL": "https://control.invalid/api/node-enrollment/redeem",
        "FLUXOMNI_ENROLLMENT_CODE": "fixture-enrollment-code",
        "FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN": "test-token",
        "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST": "127.0.0.1",
        "FLUXOMNI_MEDIA_NODE_ID": "test-node",
        "FLUXOMNI_MEDIA_NODE_NAME": "Test Node",
        "FLUXOMNI_CAPACITY_UPGRADE_TIMEOUT_SECONDS": "1",
        "WITH_INITIAL_UPGRADE": "0",
        "WITH_UFW": "0",
        "WITH_FIREWALLD": "0",
    }

    def run(target, overrides=None, arguments=None, downloaded_runtime=False, password=None, piped=False, stdin=None):
        if arguments is None:
            arguments = []
            if (destination / ".env").exists():
                arguments = ["--capacity-upgrade", "drained"] if target == "full" else ["--capacity-upgrade", "node", "--confirm-control-plane-ready"]
        entrypoint = ROOT / "install.sh"
        if downloaded_runtime:
            entrypoint = tmp_path / "downloaded-runtime.sh"
            shutil.copyfile(ROOT / "scripts/install-runtime.sh", entrypoint)
        command = ["bash", "-s", "--"] if piped else ["bash", str(entrypoint)]
        return subprocess.run([*command, target, *arguments], cwd=tmp_path, env={**env, **(overrides or {})},
                              stdin=stdin, input=entrypoint.read_text() if piped else password, text=True, capture_output=True, timeout=30)

    return assets, destination, run


# @lat: [[installation#Installer regression coverage]]
@pytest.mark.parametrize("target,asset", [("full", "docker-compose.yml"), ("media-node", "docker-compose.media-node.yml")])
@pytest.mark.parametrize("limits", [None, {"nproc": 2048}, {"nofile": {"soft": 131072, "hard": 131072}}])
@pytest.mark.parametrize("mapping_style", ["block", "flow", "alias"])
def test_installs_and_reruns_preserve_data_and_supply_file_limits(installation, target, asset, limits, mapping_style):
    assets, destination, run = installation
    source = assets / asset
    config = yaml.safe_load(source.read_text())
    media = config["services"]["media-node"]
    if limits is None:
        media.pop("ulimits")  # Shape of the published v26.3.2 assets.
    else:
        media["ulimits"] = limits
    if mapping_style == "alias" and limits is not None:
        config = {"x-limits": limits, **config}
    source.write_text(yaml.safe_dump(config, sort_keys=False, default_flow_style=None if mapping_style == "flow" else False))
    original_assets = source.read_bytes()
    first = run(target)
    assert first.returncode == 0, first.stdout + first.stderr
    started = json.loads((destination / "started.json").read_text())
    expected = {"nofile": {"soft": 65536, "hard": 65536}, **(limits or {})}
    assert started["services"]["media-node"]["ulimits"] == expected
    assert ("control-plane" in started["services"]) == (target == "full")
    assert (destination / "compose.release.yml").read_bytes() == original_assets
    media_service = started["services"]["media-node"]
    assert media_service["image"].endswith(":v26.3.2")
    assert any(volume["type"] == "bind" and volume["source"] == str(destination / "data") for volume in media_service["volumes"])
    with (destination / ".env").open("a") as env_file:
        env_file.write("ENV_FILE_SENTINEL=loaded\n")
    env_before = (destination / ".env").read_text()
    with sqlite3.connect(destination / "data/state.db") as connection:
        connection.execute("CREATE TABLE sentinel(value TEXT)")
        connection.execute("INSERT INTO sentinel VALUES('preserved')")
    override = destination / "docker-compose.override.yml"
    override.write_text("services:\n  media-node:\n    environment:\n      OPERATOR_SETTING: retained\n")
    override_before = override.read_bytes()
    second = run(target)
    assert second.returncode == 0, second.stdout + second.stderr
    with sqlite3.connect(destination / "data/state.db") as connection:
        assert connection.execute("SELECT value FROM sentinel").fetchone() == ("preserved",)
    assert (destination / ".env").read_text() == env_before
    assert override.read_bytes() == override_before
    started = json.loads((destination / "started.json").read_text())
    assert started["services"]["media-node"]["ulimits"] == expected
    assert started["services"]["media-node"]["environment"]["OPERATOR_SETTING"] == "retained"
    assert started["services"]["media-node"]["environment"]["ENV_FILE_SENTINEL"] == "loaded"


# @lat: [[installation#Effective limit verification]]
@pytest.mark.parametrize("target", ["full", "media-node"])
def test_operator_override_with_insufficient_limit_fails_installation(installation, target):
    _, destination, run = installation
    destination.mkdir()
    override = destination / "docker-compose.override.yml"
    override.write_text("services:\n  media-node:\n    ulimits:\n      nofile:\n        soft: 1024\n        hard: 1024\n")
    result = run(target)
    assert result.returncode != 0
    assert "requires at least 1128 open files" in result.stderr
    assert "is ready" not in result.stdout
    assert "is connected" not in result.stdout


@pytest.mark.parametrize("asset", ["docker-compose.yml", "docker-compose.media-node.yml"])
def test_manual_deployment_assets_include_file_limits(asset):
    config = yaml.safe_load((ROOT / asset).read_text())
    assert config["services"]["media-node"]["ulimits"]["nofile"] == {"soft": 65536, "hard": 65536}


# @lat: [[installation#Compose version requirement]]
def test_unsupported_compose_leaves_existing_installation_untouched(installation):
    assets, destination, run = installation
    (assets / "compose-version.txt").write_text("v2.19.1")
    destination.mkdir()
    compose = destination / "docker-compose.yml"
    compose.write_text("existing compose sentinel")
    result = run("full")
    assert result.returncode != 0
    assert "Docker Compose 2.20.0 or newer" in result.stdout
    assert compose.read_text() == "existing compose sentinel"
    assert not (destination / "started.json").exists()


# @lat: [[installation#Publisher Port Regression Coverage]]
@pytest.mark.parametrize("target", ["full", "media-node"])
@pytest.mark.parametrize("firewall", ["WITH_UFW", "WITH_FIREWALLD"])
def test_publish_ports_preserve_mapping_advertisement_and_firewall(installation, target, firewall):
    assets, destination, run = installation
    result = run(target)
    assert result.returncode == 0, result.stdout + result.stderr
    media = json.loads((destination / "started.json").read_text())["services"]["media-node"]
    assert media["environment"]["FLUXOMNI_MEDIA_NODE_WHIP_PORT"] == "8003"
    assert media["environment"]["FLUXOMNI_SRS_RTC_PORT"] == "8000"
    assert any(p["target"] == 8003 and p["published"] == "8003" and p["protocol"] == "tcp" for p in media["ports"])
    assert "rtmp://127.0.0.1:1935/app" in result.stdout
    custom = {
        "FLUXOMNI_MEDIA_NODE_RTMP_PORT": "21387",
        "FLUXOMNI_MEDIA_NODE_HLS_PORT": "22387",
        "FLUXOMNI_MEDIA_NODE_SRT_PORT": "25387",
        "FLUXOMNI_MEDIA_NODE_WHIP_PORT": "27387",
        "FLUXOMNI_SRS_RTC_PORT": "26387",
        "FLUXOMNI_SRS_CANDIDATE": "media.example.com",
        firewall: "1",
    }
    result = run(target, custom)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "rtmp://127.0.0.1:21387/app" in result.stdout
    # No overrides: saved port and candidate choices must survive reinstall.
    result = run(target, {firewall: "1"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "rtmp://127.0.0.1:21387/app" in result.stdout
    media = json.loads((destination / "started.json").read_text())["services"]["media-node"]
    for name, value in custom.items():
        if name.startswith("FLUXOMNI_"):
            assert media["environment"][name] == value
    for host, container, protocol in [(21387, 1935, "tcp"), (22387, 8000, "tcp"), (25387, 10080, "udp"), (27387, 8003, "tcp"), (26387, 26387, "udp")]:
        assert any(p["target"] == container and p["published"] == str(host) and p["protocol"] == protocol for p in media["ports"])
    commands = [json.loads(line) for line in (assets.parent / "firewall.jsonl").read_text().splitlines()]
    for port, protocol in [(21387, "tcp"), (22387, "tcp"), (27387, "tcp"), (25387, "udp"), (26387, "udp")]:
        expected = ["ufw", "allow", f"{port}/{protocol}"] if firewall == "WITH_UFW" else ["firewall-cmd", "--zone=public", "--permanent", f"--add-port={port}/{protocol}"]
        assert commands.count(expected) == 2


# @lat: [[installation#Media node video cache]]
def test_full_install_isolates_writable_node_cache(installation):
    _, destination, run = installation
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    services = json.loads((destination / "started.json").read_text())["services"]
    assert "garage" in services
    for name, service in services.items():
        assert service["user"] == f"{os.getuid()}:{os.getgid()}"
        assert service["cap_drop"] == ["ALL"]
        assert "no-new-privileges:true" in service["security_opt"]
        if name != "frontend":
            assert not service.get("cap_add")
    control = services["control-plane"]["environment"]
    assert control["AWS_REQUEST_CHECKSUM_CALCULATION"] == "WHEN_REQUIRED"
    assert "endpoint_url=http://garage:3900" in control["FLUXOMNI_STORAGE_BACKEND"]
    for service in ("media-node", "frontend"):
        assert control["AWS_SECRET_ACCESS_KEY"] not in json.dumps(services[service])
    mounts = services["media-node"]["volumes"]
    cache, = [mount for mount in mounts if mount["target"] == "/app/fluxomni-data/videos"]
    assert cache["type"] == "volume"
    assert not cache.get("read_only", False)
    assert cache["volume"]["nocopy"]
    assert all(mount.get("source") != cache["source"] for mount in services["control-plane"]["volumes"])


def test_full_install_persists_dvr_retention_and_rejects_invalid(installation):
    _, destination, run = installation
    overrides = {
        "FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS": "86400",
        "FLUXOMNI_DVR_RETENTION_MAX_BYTES": "1048576",
        "FLUXOMNI_DVR_RETENTION_INTERVAL_SECS": "0",
    }
    result = run("full", overrides)
    assert result.returncode == 0, result.stdout + result.stderr
    env = (destination / ".env").read_text()
    started = json.loads((destination / "started.json").read_text())
    control = started["services"]["control-plane"]["environment"]
    for name, value in overrides.items():
        assert f"{name}={value}" in env
        assert control[name] == value
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    control = json.loads((destination / "started.json").read_text())["services"]["control-plane"]["environment"]
    assert control["FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS"] == "86400"
    result = run("full", {"FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS": "nope"})
    assert result.returncode != 0
    assert "FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS must be a non-negative integer." in result.stdout + result.stderr
    assert "FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS=86400" in (destination / ".env").read_text()


PREPARATION = {
    'FLUXOMNI_PREPARATION_CGROUP_ENABLED': '1',
    'FLUXOMNI_PREPARATION_CPU_MILLICORES': '500',
    'FLUXOMNI_PREPARATION_MEMORY_MIB': '1024',
    'FLUXOMNI_PREPARATION_TASKS': '64',
}


def started_node(destination):
    return json.loads((destination / 'started.json').read_text())['services']['media-node']


@pytest.mark.parametrize("enabled", ["", "1"])
def test_fresh_install_enables_preparation_with_detected_budgets(installation, enabled):
    _, destination, run = installation
    result = run("full", {"FLUXOMNI_PREPARATION_CGROUP_ENABLED": enabled, "FLUXOMNI_PREPARATION_DETECT_CPUS": "4", "FLUXOMNI_PREPARATION_DETECT_MEMORY_KIB": str(8 * 1024 * 1024)})
    assert result.returncode == 0, result.stdout + result.stderr
    if not enabled:
        assert "Preparation limits are on by default: 1000 millicores, 2048 MiB, 256 threads." in result.stdout
    node = started_node(destination)
    assert node["cgroup"] == "host"
    assert node["environment"]["FLUXOMNI_PREPARATION_CPU_MILLICORES"] == "1000"
    assert node["environment"]["FLUXOMNI_PREPARATION_MEMORY_MIB"] == "2048"
    assert node["environment"]["FLUXOMNI_PREPARATION_TASKS"] == "256"


def test_fresh_install_skips_when_controllers_are_missing(installation):
    _, destination, run = installation
    result = run("full", {"TEST_SUBTREE_CONTROL": ""})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "controllers are not enabled" in result.stderr
    assert "cgroup" not in started_node(destination)


def test_fresh_install_skips_when_systemd_check_fails(installation):
    _, destination, run = installation
    result = run("full", {"TEST_SYSTEMCTL_FAIL": "1"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "systemd did not accept" in result.stderr
    assert "cgroup" not in started_node(destination)


def test_fresh_install_fills_only_the_empty_budgets(installation):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PREPARATION_TASKS": "512",
        "FLUXOMNI_PREPARATION_DETECT_CPUS": "4",
        "FLUXOMNI_PREPARATION_DETECT_MEMORY_KIB": str(8 * 1024 * 1024),
    })
    assert result.returncode == 0, result.stdout + result.stderr
    node = started_node(destination)
    assert node["environment"]["FLUXOMNI_PREPARATION_CPU_MILLICORES"] == "1000"
    assert node["environment"]["FLUXOMNI_PREPARATION_MEMORY_MIB"] == "2048"
    assert node["environment"]["FLUXOMNI_PREPARATION_TASKS"] == "512"


def test_fresh_install_skips_preparation_on_docker_desktop(installation):
    assets, destination, run = installation
    result = run("full", {"TEST_DOCKER_OS": "Docker Desktop"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "not Docker Desktop" in result.stderr
    events = [json.loads(line) for line in (assets.parent / "docker.jsonl").read_text().splitlines()]
    inspected = {args[2] for args in events if args[:2] == ["volume", "inspect"]}
    initialized = {args[args.index("--mount") + 1].split(",")[1] for args in events if args[0] == "run"}
    assert inspected and initialized == {"source=" + name for name in inspected}
    for service in json.loads((destination / "started.json").read_text())["services"].values():
        assert service["user"] == f"{os.getuid()}:{os.getgid()}"
    assert "cgroup" not in started_node(destination)


def test_fresh_install_skips_preparation_on_wsl(installation):
    _, destination, run = installation
    result = run("full", {"TEST_KERNEL_RELEASE": "5.15.0-microsoft-standard-WSL2"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "not WSL" in result.stderr
    assert "cgroup" not in started_node(destination)


def test_fresh_install_skips_preparation_when_the_host_cannot_enforce_it(installation):
    _, destination, run = installation
    result = run("full", {"TEST_HOST_OS": "Darwin"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Preparation limits stay off" in result.stderr
    assert "cgroup" not in started_node(destination)


def test_existing_install_without_a_saved_flag_does_not_turn_preparation_on(installation):
    _, destination, run = installation
    assert run("full", {"FLUXOMNI_PREPARATION_CGROUP_ENABLED": "0"}).returncode == 0
    env = destination / ".env"
    env.write_text("\n".join(line for line in env.read_text().splitlines() if not line.startswith("FLUXOMNI_PREPARATION_")) + "\n")
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "cgroup" not in started_node(destination)


# @lat: [[installation#Preparation installer regression coverage]]
@pytest.mark.parametrize('target', ['full', 'media-node'])
def test_preparation_enable_preserve_update_disable_reenable(installation, target):
    assets, destination, run = installation
    # Keep this lifecycle on an explicit off start. A fresh install now turns limits on.
    assert run(target, {"FLUXOMNI_PREPARATION_CGROUP_ENABLED": "0"}).returncode == 0
    assert 'cgroup' not in started_node(destination)
    assert not any(k in started_node(destination)['environment'] for k in PREPARATION if k != 'FLUXOMNI_PREPARATION_CGROUP_ENABLED')
    first = run(target, PREPARATION)
    assert first.returncode == 0, first.stdout + first.stderr
    node = started_node(destination)
    assert node['cgroup'] == 'host' and node['user'] == f"{os.getuid()}:{os.getgid()}"
    assert node["init"] is True
    assert node['cgroup_parent'].endswith('.slice')
    mount = next(v for v in node['volumes'] if v['target'] == '/preparation-cgroup')
    assert mount['source'] == f"/sys/fs/cgroup/{node['cgroup_parent']}/budget/workers"
    assert mount['type'] == 'bind' and not mount.get('read_only')
    assert isinstance(mount.get('bind'), dict)
    assert mount['bind'].get('create_host_path', False) is False
    assert node['environment']['FLUXOMNI_PREPARATION_CGROUP_ROOT'] == '/preparation-cgroup'
    for key, value in PREPARATION.items():
        assert node['environment'][key] == value
    saved = (destination / '.env').read_bytes()
    assert run(target).returncode == 0
    assert (destination / '.env').read_bytes() == saved
    result = run(target, {'FLUXOMNI_PREPARATION_CPU_MILLICORES': '750'})
    assert result.returncode == 0, result.stdout + result.stderr
    assert started_node(destination)['environment']['FLUXOMNI_PREPARATION_CPU_MILLICORES'] == '750'
    disabled = run(target, {'FLUXOMNI_PREPARATION_CGROUP_ENABLED': '0'})
    assert disabled.returncode == 0, disabled.stdout + disabled.stderr
    node = started_node(destination)
    assert 'cgroup' not in node
    assert not any(k in node['environment'] for k in PREPARATION if k != 'FLUXOMNI_PREPARATION_CGROUP_ENABLED')
    assert not any(v['target'] == '/preparation-cgroup' for v in node['volumes'])
    operations = [json.loads(line) for line in (assets.parent / 'preparation.jsonl').read_text().splitlines()]
    assert operations[-1][0] == 'disable'
    assert run(target).returncode == 0
    reenabled = run(target, {'FLUXOMNI_PREPARATION_CGROUP_ENABLED': '1'})
    assert reenabled.returncode == 0, reenabled.stdout + reenabled.stderr
    assert started_node(destination)['environment']['FLUXOMNI_PREPARATION_CPU_MILLICORES'] == '750'
    assert started_node(destination)['environment']['FLUXOMNI_PREPARATION_MEMORY_MIB'] == '1024'


# @lat: [[installation#GPU encoding]]
@pytest.mark.parametrize("target", ["full", "media-node"])
def test_gpu_option_is_saved_until_it_is_turned_off(installation, target):
    _, destination, run = installation
    devices = lambda: started_node(destination).get("deploy", {}).get("resources", {}).get("reservations", {}).get("devices")
    capabilities = lambda: started_node(destination)["environment"]["FLUXOMNI_MEDIA_NODE_CAPABILITIES"]
    assert run(target, {"FLUXOMNI_MEDIA_NODE_CAPABILITIES": "public_egress"}).returncode == 0
    assert not devices() and capabilities() == "public_egress"

    def change(value=None):
        upgrade = ["--capacity-upgrade", "drained"] if target == "full" else ["--capacity-upgrade", "node", "--confirm-control-plane-ready"]
        result = run(target, arguments=upgrade + (["--gpu", value] if value else []))
        assert result.returncode == 0, result.stdout + result.stderr

    for value in ("on", None):
        change(value)
        assert devices()[0]["driver"] == "nvidia" and devices()[0]["capabilities"] == ["gpu"]
        assert "video" in started_node(destination)["environment"]["NVIDIA_DRIVER_CAPABILITIES"]
        assert capabilities() == "public_egress,gpu_transcode"
    change("off")
    assert not devices() and capabilities() == "public_egress"


# @lat: [[installation#Node forwarding port]]
@pytest.mark.parametrize("target", ["full", "media-node"])
def test_forwarding_port_is_published_only_while_it_is_enabled(installation, target):
    assets, destination, run = installation

    def forwarding(values):
        result = run(target, values)
        assert result.returncode == 0, result.stdout + result.stderr
        node = started_node(destination)
        mapped = [(p["published"], p["target"], p["protocol"]) for p in node["ports"] if p["target"] == 18005]
        assert len(node["ports"]) > len(mapped)
        return mapped, node["environment"].get("FLUXOMNI_MEDIA_NODE_FORWARDING_PORT", "")

    assert forwarding({"WITH_UFW": "1"}) == ([], "")
    opened = ([("18005", 18005, "tcp")], "18005")
    assert forwarding({"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "18005", "WITH_UFW": "1"}) == opened
    assert forwarding({}) == opened
    assert forwarding({"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "off"}) == ([], "")
    assert forwarding({}) == ([], "")
    commands = [json.loads(line) for line in (assets.parent / "firewall.jsonl").read_text().splitlines()]
    assert commands.count(["ufw", "allow", "18005/tcp"]) == 1


@pytest.mark.parametrize("values", [
    {"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "0"},
    {"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "70000"},
    {"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "127.0.0.1:8005"},
    {"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "8005", "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST": ""},
])
def test_unusable_forwarding_port_does_not_start_the_node(installation, values):
    _, destination, run = installation
    result = run("media-node", values)
    assert result.returncode != 0
    assert "Node forwarding port" in result.stderr
    assert not (destination / "started.json").exists()


def test_vpn_address_is_kept_for_the_forwarding_port(installation):
    _, destination, run = installation
    values = {"FLUXOMNI_MEDIA_NODE_FORWARDING_PORT": "18005", "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST": "", "FLUXOMNI_FORWARDING_PRIVATE_IP": "100.100.1.2"}
    for settings in (values, {"FLUXOMNI_MEDIA_NODE_PUBLIC_HOST": ""}):
        result = run("media-node", settings)
        assert result.returncode == 0, result.stdout + result.stderr
        node = started_node(destination)
        assert node["environment"]["FLUXOMNI_FORWARDING_PRIVATE_IP"] == "100.100.1.2"
        assert [port["target"] for port in node["ports"]] == [18005]
    # An empty value removes the VPN address. The node then gives its public host.
    for settings in ({"FLUXOMNI_FORWARDING_PRIVATE_IP": "", "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST": "media.example.com"}, {}):
        result = run("media-node", settings)
        assert result.returncode == 0, result.stdout + result.stderr
        assert started_node(destination)["environment"]["FLUXOMNI_FORWARDING_PRIVATE_IP"] == ""


def test_missing_gpu_access_keeps_the_existing_install(installation):
    _, destination, run = installation
    assert run("media-node").returncode == 0
    saved = {name: (destination / name).read_bytes() for name in (".env", "docker-compose.yml")}
    upgrade = ["--capacity-upgrade", "node", "--confirm-control-plane-ready", "--gpu", "on"]
    result = run("media-node", {"TEST_GPU_FAIL": "1"}, upgrade)
    assert result.returncode != 0 and "NVIDIA Container Toolkit" in result.stderr
    assert {name: (destination / name).read_bytes() for name in saved} == saved


@pytest.mark.parametrize('value', ['0', '-1', '1.5', 'abc', '9999999999999999999999999999', '01', '1\nPRIVILEGED=true'])
@pytest.mark.parametrize('key', ['FLUXOMNI_PREPARATION_CPU_MILLICORES', 'FLUXOMNI_PREPARATION_MEMORY_MIB', 'FLUXOMNI_PREPARATION_TASKS'])
def test_invalid_preparation_budget_does_not_mutate_existing_install(installation, key, value):
    _, destination, run = installation
    assert run('full').returncode == 0
    before = {p.name: p.read_bytes() for p in destination.iterdir() if p.is_file()}
    result = run('full', {**PREPARATION, key: value})
    assert result.returncode != 0
    assert {p.name: p.read_bytes() for p in destination.iterdir() if p.is_file()} == before


@pytest.mark.parametrize('target', ['full', 'media-node'])
def test_partial_preparation_configuration_rejected(installation, target):
    _, destination, run = installation
    result = run(target, {'FLUXOMNI_PREPARATION_CGROUP_ENABLED': '1', 'FLUXOMNI_PREPARATION_CPU_MILLICORES': '500'})
    assert result.returncode != 0
    assert not destination.exists()


# @lat: [[installation#Preparation host prerequisites]]
@pytest.mark.parametrize('override', [
    {'TEST_HOST_OS': 'Darwin'}, {'TEST_CGROUP_FS': 'tmpfs'},
    {'TEST_DOCKER_INFO': '2 cgroupfs []'}, {'TEST_DOCKER_INFO': '1 []'}, {'TEST_DOCKER_INFO': '2 systemd ["name=rootless"]'},
    {'TEST_DOCKER_INFO': '2 systemd ["name=userns"]'},
    {'TEST_DOCKER_ENDPOINT': 'ssh://other-host'}, {'DOCKER_HOST': 'tcp://other-host:2375'},
])
def test_preparation_host_preflight_rejects_unsupported_install(installation, override):
    _, destination, run = installation
    result = run('full', {**PREPARATION, **override})
    assert result.returncode != 0
    assert not destination.exists()


@pytest.mark.parametrize('change', [
    {'user': '0:0'}, {'init': False}, {'cgroup_parent': 'system.slice'}, {'cgroup': 'private'}, {'privileged': True},
    {'environment': {'FLUXOMNI_PREPARATION_CPU_MILLICORES': '2000'}},
    {'volumes': [{'type': 'bind', 'source': '/sys/fs/cgroup', 'target': '/preparation-cgroup', 'read_only': True}]},
])
def test_preparation_effective_override_rejected_and_configuration_restored(installation, change):
    _, destination, run = installation
    assert run('full').returncode == 0
    override = destination / 'docker-compose.override.yml'
    override.write_text(yaml.safe_dump({'services': {'media-node': change}}))
    before = {p.name: p.read_bytes() for p in destination.iterdir() if p.is_file() and p.name != 'states.json'}
    result = run('full', PREPARATION)
    assert result.returncode != 0
    assert 'unsafe preparation Compose' in result.stderr
    assert {p.name: p.read_bytes() for p in destination.iterdir() if p.is_file() and p.name != 'states.json'} == before
    # Stopping the updater before candidate rendering is an intended service
    # transition. Rejected configuration must keep execution and its owner alive.
    states = json.loads((destination / 'states.json').read_text())
    assert states.get('watchtower', False) is False
    assert states['control-plane'] is True and states['media-node'] is True


@pytest.mark.parametrize('failure', ['TEST_PROVISION_FAIL', 'TEST_ENFORCEMENT_FAIL', 'TEST_ISOLATION_UNAVAILABLE'])
def test_preparation_failure_does_not_report_installation_ready(installation, failure):
    _, destination, run = installation
    assert run('full').returncode == 0
    saved = (destination / '.env').read_bytes()
    result = run('full', {**PREPARATION, failure: '1'})
    assert result.returncode != 0
    assert 'is ready' not in result.stdout
    if failure == 'TEST_PROVISION_FAIL':
        assert (destination / '.env').read_bytes() == saved


def test_preparation_supported_to_unsupported_image_rerun_cannot_reuse_old_limit_proof(installation):
    _, destination, run = installation
    supported = run('full', PREPARATION)
    assert supported.returncode == 0, supported.stdout + supported.stderr
    # The Docker stub still reports matching root limits; only positive current
    # startup evidence disappears, as with an older image ignoring these envs.
    unsupported = run('full', {'TEST_UNSUPPORTED_IMAGE': '1'})
    assert unsupported.returncode != 0
    assert 'did not confirm preparation enforcement' in unsupported.stderr
    assert 'is ready' not in unsupported.stdout
    assert started_node(destination)['environment']['FLUXOMNI_PREPARATION_CPU_MILLICORES'] == '500'


@pytest.mark.parametrize('bind,accepted', [({}, True), ({'create_host_path': False}, True), ({'create_host_path': True}, False), (None, False)])
def test_preparation_rendered_bind_creation_policy(bind, accepted):
    root = '/sys/fs/cgroup/fluxomniowned.slice/budget/workers'
    volume = {'type': 'bind', 'source': root, 'target': '/preparation-cgroup'}
    if bind is not None:
        volume['bind'] = bind
    config = {'services': {'media-node': {
        'user': '999:999', 'init': True, 'cgroup_parent': 'fluxomniowned.slice', 'cgroup': 'host', 'volumes': [volume],
        'environment': {**{key: value for key, value in PREPARATION.items() if key != 'FLUXOMNI_PREPARATION_CGROUP_ENABLED'}, 'FLUXOMNI_PREPARATION_CGROUP_ROOT': '/preparation-cgroup'},
    }}}
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/verify-preparation-compose.py'), root, '500', '1024', '64', '999:999'], input=json.dumps(config), text=True, capture_output=True)
    assert (result.returncode == 0) is accepted, result.stderr


def capacity_snapshot(destination, initialized):
    with sqlite3.connect(destination / 'data/state.db') as connection:
        connection.execute('UPDATE assignment_snapshots SET payload=?', (json.dumps({'capacity_initialized': initialized}),))


# @lat: [[installation#Capacity maintenance selection tests]]
def test_existing_install_requires_explicit_maintenance_and_initial_confirmation(installation):
    assets, destination, run = installation
    assert run('full').returncode == 0
    before = (destination / '.env').read_bytes()
    log = assets.parent / 'docker.jsonl'
    log.write_text('')
    for arguments in [[], ['--capacity-upgrade', 'initial']]:
        result = run('full', arguments=arguments)
        assert result.returncode != 0
        assert not log.read_text()
        assert (destination / '.env').read_bytes() == before


# @lat: [[installation#Capacity raw acknowledgement tests]]
def test_runtime_acknowledgement_is_not_an_installer_shortcut(installation):
    _, destination, run = installation
    result = run('full', {'FLUXOMNI_CAPACITY_UPGRADE_STOPPED': 'true'})
    assert result.returncode != 0
    assert not destination.exists()
    assert run('full').returncode == 0
    with (destination / '.env').open('a') as stream:
        stream.write('FLUXOMNI_CAPACITY_UPGRADE_STOPPED=true\n')
    before = (destination / '.env').read_bytes()
    result = run('full', arguments=['--capacity-upgrade', 'initial', '--confirm-execution-stopped'])
    assert result.returncode != 0
    assert (destination / '.env').read_bytes() == before


# @lat: [[installation#Capacity real Compose upgrade tests]]
def test_initial_upgrade_and_drained_restart_use_the_same_saved_database(installation):
    assets, destination, run = installation
    assert run('full').returncode == 0
    # Model an updater left running by an earlier opt-in deployment. Its
    # profile is inactive in today's environment, but maintenance must stop it.
    states = json.loads((destination / 'states.json').read_text())
    states['watchtower'] = True
    (destination / 'states.json').write_text(json.dumps(states))
    watchtower = {'environment': {}, 'volumes': []}
    (destination / 'watchtower.json').write_text(json.dumps(watchtower))
    capacity_snapshot(destination, False)
    (assets.parent / 'docker.jsonl').write_text('')
    initial = run('full', arguments=['--capacity-upgrade', 'initial', '--confirm-execution-stopped'])
    assert initial.returncode == 0, initial.stdout + initial.stderr
    config = json.loads((destination / 'control-plane.json').read_text())
    assert 'FLUXOMNI_CAPACITY_UPGRADE_STOPPED' not in config['environment']
    assert 'FLUXOMNI_CAPACITY_UPGRADE_STOPPED' not in (destination / '.env').read_text()
    assert not list(destination.glob('.capacity-upgrade-*'))
    states = json.loads((destination / 'states.json').read_text())
    assert states['watchtower'] is False
    assert states['media-node'] is True
    events = [json.loads(line) for line in (assets.parent / 'docker.jsonl').read_text().splitlines()]
    early_stop = ['compose', '--profile', 'auto-update', 'stop', '--timeout', '30', 'watchtower']
    stop_index = events.index(early_stop)
    assert not any(e[:2] == ['compose', 'pull'] for e in events[:stop_index])
    assert not any(e[:2] == ['inspect', 'control-plane'] for e in events[:stop_index])
    assert any(e[:2] == ['compose', 'pull'] for e in events[stop_index + 1:])
    assert run('full', arguments=['--capacity-upgrade', 'drained']).returncode == 0
    # Even a fully drained initialized ledger must not use initial mode again.
    log = assets.parent / 'docker.jsonl'
    log.write_text('')
    repeated = run('full', arguments=['--capacity-upgrade', 'initial', '--confirm-execution-stopped'])
    assert repeated.returncode != 0
    events = [json.loads(line) for line in log.read_text().splitlines()]
    assert not any(e[:2] in (['compose', 'stop'], ['compose', 'up']) for e in events)


@pytest.mark.parametrize('failure', ['TEST_CAPACITY_API_FAIL', 'TEST_CAPACITY_INITIALIZATION_FAIL', 'TEST_CAPACITY_UNSUPPORTED'])
def test_initial_candidate_failure_retains_state_and_never_starts_media(installation, failure):
    assets, destination, run = installation
    assert run('full').returncode == 0
    capacity_snapshot(destination, False)
    (assets.parent / 'docker.jsonl').write_text('')
    result = run('full', {failure: '1'}, arguments=['--capacity-upgrade', 'initial', '--confirm-execution-stopped'])
    assert result.returncode != 0
    states = json.loads((destination / 'states.json').read_text())
    assert states['media-node'] is False
    assert states['control-plane'] is False
    assert (destination / 'data/state.db').is_file()
    assert not list(destination.glob('.capacity-upgrade-*'))
    assert 'FLUXOMNI_CAPACITY_UPGRADE_STOPPED' not in (destination / '.env').read_text()
    if failure == 'TEST_CAPACITY_INITIALIZATION_FAIL':
        retry = run('full', arguments=['--capacity-upgrade', 'initial', '--confirm-execution-stopped'])
        assert retry.returncode == 0, retry.stdout + retry.stderr


def test_standalone_node_cannot_initialize_the_remote_ledger(installation):
    _, destination, run = installation
    result = run('media-node', arguments=['--capacity-upgrade', 'initial', '--confirm-execution-stopped'])
    assert result.returncode != 0
    assert not destination.exists()


def test_standalone_maintenance_stops_updater_before_candidate_pull(installation):
    assets, destination, run = installation
    assert run('media-node').returncode == 0
    states = json.loads((destination / 'states.json').read_text())
    states['watchtower'] = True
    (destination / 'states.json').write_text(json.dumps(states))
    log = assets.parent / 'docker.jsonl'
    log.write_text('')
    result = run('media-node')
    assert result.returncode == 0, result.stdout + result.stderr
    events = [json.loads(line) for line in log.read_text().splitlines()]
    stop = events.index(['compose', '--profile', 'auto-update', 'stop', '--timeout', '30', 'watchtower'])
    assert stop < events.index(['compose', 'pull'])
    states = json.loads((destination / 'states.json').read_text())
    assert states['watchtower'] is False and states['media-node'] is True


# @lat: [[installation#Incomplete fresh installation retry tests]]
@pytest.mark.parametrize('target', ['full', 'media-node'])
@pytest.mark.parametrize('failure', ['TEST_PULL_FAIL', 'TEST_START_FAIL'])
def test_unstarted_first_install_can_retry_without_maintenance(installation, target, failure):
    _, destination, run = installation
    first = run(target, {failure: '1'}, arguments=[])
    assert first.returncode != 0
    assert (destination / '.install-pending').read_text().strip() == 'v1:' + target
    assert (destination / 'data/state.db').stat().st_size == 0
    retry = run(target, arguments=[])
    assert retry.returncode == 0, retry.stdout + retry.stderr
    assert not (destination / '.install-pending').exists()
    assert 'FLUXOMNI_CAPACITY_UPGRADE_STOPPED' not in (destination / '.env').read_text()


@pytest.mark.parametrize('marker', ['v9:full', 'v1:media-node', 'v1:full'])
def test_pending_marker_cannot_bypass_an_established_deployment(installation, marker):
    assets, destination, run = installation
    assert run('full').returncode == 0
    pending = destination / '.install-pending'
    pending.write_text(marker + '\n')
    database_before = (destination / 'data/state.db').read_bytes()
    log = assets.parent / 'docker.jsonl'
    log.write_text('')
    assert run('full', arguments=[]).returncode != 0
    assert (destination / 'data/state.db').read_bytes() == database_before
    events = [json.loads(line) for line in log.read_text().splitlines()]
    assert not any(e[:2] == ['compose', 'pull'] or e[:2] == ['compose', 'up'] for e in events)
    # Explicit drained maintenance uses normal ledger evidence and graduates
    # the failed bootstrap marker only after successful verification.
    assert run('full', arguments=['--capacity-upgrade', 'drained']).returncode == 0
    assert not pending.exists()


# @lat: [[installation#Connect discovery tests]]
@pytest.mark.parametrize("auto", [True, False])
def test_connect_discovers_only_on_fresh_https(installation, auto):
    assets, destination, run = installation
    key = {"keyId": "gateway-1", "publicKey": "B" * 42 + "A"}
    settings = {"TEST_DISCOVERY": json.dumps(key)}
    origin = "https://studio.example.org"
    if auto:
        settings.update(WITH_AUTO_HTTPS="1", FLUXOMNI_PUBLIC_HOST="studio.example.org")
    else:
        settings.update(FLUXOMNI_PUBLIC_URL=origin)
    result = run("full", settings)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"Web UI: {origin}" in result.stdout.splitlines()
    config = destination / "gateway.json"
    saved = json.loads(config.read_text())
    assert saved["origin"] == origin
    assert saved["portalOrigin"] == "https://app.fluxomni.io"
    assert saved["initialGatewayKey"] == key
    result = run("full", {"TEST_DISCOVERY": json.dumps(dict(key, keyId="replacement"))})
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"Web UI: {origin}" in result.stdout.splitlines()
    assert json.loads(config.read_text()) == saved
    assert (assets.parent / "discoveries").read_text().splitlines() == ["GET"]


@pytest.mark.parametrize("response", [
    "", "invalid", "{}", '{"keyId":"first","keyId":"next","publicKey":"' + "A"*43 + '"}',
    json.dumps({"keyId": "invalid id", "publicKey": "A"*43}),
    json.dumps({"keyId": "gateway", "publicKey": "B"*43}),
    json.dumps({"keyId": "gateway", "publicKey": "A"*43, "other": 1}),
    " "*1025 + json.dumps({"keyId": "gateway", "publicKey": "A"*43}),
])
def test_invalid_discovery_continues_without_connect(installation, response):
    _, destination, run = installation
    result = run("full", {"FLUXOMNI_PUBLIC_URL": "https://studio.example.org", "TEST_DISCOVERY": response})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "discovery failed" in result.stderr
    assert not (destination / "gateway.json").exists()
    assert not (destination / "compose.installer-connect.yml").exists()


@pytest.mark.parametrize("settings", [
    {"FLUXOMNI_CONNECT_ENABLED": "0"},
    {"FLUXOMNI_PUBLIC_URL": "https://app.fluxomni.io"},
    {"FLUXOMNI_PUBLIC_URL": "http://studio.example.org"},
    {"FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "manual", "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A"*43},
])
def test_no_automatic_request(installation, settings):
    assets, _, run = installation
    result = run("full", {"FLUXOMNI_PUBLIC_URL": "https://studio.example.org", **settings})
    assert result.returncode == 0, result.stdout + result.stderr
    assert not (assets.parent / "discoveries").exists()


@pytest.mark.parametrize("origin", ["https://installation.example", "https://installation.example:8443", "https://[2001:db8::1]:8443", "https://xn--bcher-kva.example"])
def test_connect_install_preserves_identity_and_rejects_missing_config(installation, origin):
    _, destination, run = installation
    settings = {
        "FLUXOMNI_PUBLIC_URL": origin,
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    }
    result = run("full", settings)
    assert result.returncode == 0, result.stdout + result.stderr
    config = destination / "gateway.json"
    original = config.read_bytes()
    assert json.loads(original)["origin"] == settings["FLUXOMNI_PUBLIC_URL"]
    assert "compose.installer-connect.yml" in (destination / "docker-compose.yml").read_text()
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    assert config.read_bytes() == original

    damaged = json.loads(original)
    damaged["installationId"] = "-"
    config.write_text(json.dumps(damaged, separators=(",", ":")))
    result = run("full")
    assert result.returncode != 0
    assert "restore the original gateway.json" in result.stderr

    config.unlink()
    result = run("full", settings)
    assert result.returncode != 0
    assert "restore gateway.json" in result.stderr
    assert not config.exists()


def test_legacy_install_does_not_adopt_custom_connect_files(installation):
    _, destination, run = installation
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    files = {
        "compose.connect.yml": "services: {}\n",
        "gateway.json": '{"custom": true}\n',
    }
    for name, content in files.items():
        (destination / name).write_text(content)

    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    for name, content in files.items():
        assert (destination / name).read_text() == content
    compose = (destination / "docker-compose.yml").read_text()
    assert "compose.connect.yml" not in compose
    assert "compose.installer-connect.yml" not in compose


@pytest.mark.parametrize("override_yaml,error", [
    ("services:\n  frontend:\n    environment:\n      FLUXOMNI_MCP_PROXY_PATHS: /mcp /mcp/*\n",
     "must retain /mcp-gateway/*"),
    ("services:\n  control-plane:\n    environment:\n      FLUXOMNI_MCP_GATEWAY_CONFIG: /other.json\n",
     "must point to the installer gateway.json"),
    ("services:\n  control-plane:\n    volumes:\n      - ./other.json:/run/fluxomni/gateway.json:ro\n",
     "must point to the installer gateway.json"),
])
def test_connect_rejects_operator_override_that_breaks_gateway(installation, override_yaml, error):
    _, destination, run = installation
    settings = {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    }
    result = run("full", settings)
    assert result.returncode == 0, result.stdout + result.stderr
    override = destination / "docker-compose.override.yml"
    override.write_text(override_yaml)
    result = run("full")
    assert result.returncode != 0
    assert error in result.stderr
    assert override.read_text() == override_yaml


# @lat: [[installation#Capacity helper source]]
@pytest.mark.parametrize("asset_source", ["custom", "resolved"])
def test_capacity_upgrade_uses_selected_installer_assets(installation, asset_source):
    _, _, run = installation
    first = run("full")
    assert first.returncode == 0, first.stdout + first.stderr
    overrides = {"TEST_STRICT_CAPACITY_SOURCE": "1"}
    if asset_source == "resolved":
        overrides.update(FLUXOMNI_REPO_RAW="", FLUXOMNI_SELFHOST_REF="", FLUXOMNI_VERSION="v26.4.0",
                         TEST_CAPACITY_HELPER_ROOT="https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost/v26.4.0")
    repeated = run("full", overrides, downloaded_runtime=asset_source == "resolved")
    assert repeated.returncode == 0, repeated.stdout + repeated.stderr

# @lat: [[installation#Guided Connect portal configuration]]
@pytest.mark.parametrize("portal", ["https://connect.fluxomni.io", "https://connect.example", "https://connect.example:8443"])
def test_connect_portal_is_explicit_and_preserves_identity(installation, portal):
    _, destination, run = installation
    settings = {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
        "FLUXOMNI_CONNECT_PORTAL_ORIGIN": portal,
    }
    result = run("full", settings)
    assert result.returncode == 0, result.stdout + result.stderr
    path = destination / "gateway.json"
    original = path.read_bytes()
    before = json.loads(original)
    assert before["portalOrigin"] == portal
    assert path.stat().st_mode & 0o777 == 0o600
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    assert path.read_bytes() == original
    result = run("full", {"FLUXOMNI_CONNECT_PORTAL_ORIGIN": "https://app.fluxomni.io"})
    assert result.returncode == 0, result.stdout + result.stderr
    after = json.loads(path.read_bytes())
    assert after.pop("portalOrigin") == "https://app.fluxomni.io"
    before.pop("portalOrigin")
    assert after == before


def test_connect_portal_can_be_added_without_replacing_existing_identity(installation):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    })
    assert result.returncode == 0, result.stdout + result.stderr
    path = destination / "gateway.json"
    original = json.loads(path.read_bytes())
    original.pop("portalOrigin")
    path.write_text(json.dumps(original, separators=(",", ":")) + "\n")
    legacy_bytes = path.read_bytes()
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    assert path.read_bytes() == legacy_bytes
    result = run("full", {"FLUXOMNI_CONNECT_PORTAL_ORIGIN": "https://connect.example"})
    assert result.returncode == 0, result.stdout + result.stderr
    configured = json.loads(path.read_bytes())
    assert configured.pop("portalOrigin") == "https://connect.example"
    assert configured == original
    saved = path.read_bytes()
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    assert path.read_bytes() == saved


def test_fresh_connect_uses_official_portal_by_default(installation):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    })
    assert result.returncode == 0, result.stdout + result.stderr
    path = destination / "gateway.json"
    assert json.loads(path.read_bytes())["portalOrigin"] == "https://app.fluxomni.io"
    original = path.read_bytes()
    result = run("full")
    assert result.returncode == 0, result.stdout + result.stderr
    assert path.read_bytes() == original


def test_default_connect_portal_cannot_be_the_installation_origin(installation):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://app.fluxomni.io",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    })
    assert result.returncode != 0
    assert not (destination / "gateway.json").exists()


@pytest.mark.parametrize("origin,portal", [
    ("https://[2001:db8::1]", "https://[2001:0db8::1]"),
    ("https://[2001:0db8::1]", "https://[2001:db8::1]"),
    ("https://[::1]", "https://[0:0:0:0:0:0:0:1]"),
    ("https://127.0.0.1", "https://127.1"),
    ("https://127.0.0.1", "https://0x7f000001"),
])
def test_connect_rejects_equivalent_ip_origins(installation, origin, portal):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": origin,
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
        "FLUXOMNI_CONNECT_PORTAL_ORIGIN": portal,
    })
    assert result.returncode != 0
    assert "distinct canonical HTTPS origin" in result.stderr
    assert not (destination / "gateway.json").exists()


def test_connect_allows_distinct_ports_on_an_ipv6_host(installation):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://[2001:db8::1]",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
        "FLUXOMNI_CONNECT_PORTAL_ORIGIN": "https://[2001:db8::1]:8443",
    })
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads((destination / "gateway.json").read_bytes())["portalOrigin"] == "https://[2001:db8::1]:8443"


@pytest.mark.parametrize("portal", [
    "http://connect.example", "https://connect.example/", "https://connect.example/path",
    "https://user@connect.example", "https://Connect.example", "https://installation.example",
    "https://[2001:0db8::2]", "https://127.1", "https://256.1", "https://example.123",
    'https://connect.example\"', "https://connect.example?next=x",
])
def test_connect_rejects_invalid_portal_before_starting_services(installation, portal):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
        "FLUXOMNI_CONNECT_PORTAL_ORIGIN": portal,
    })
    assert result.returncode != 0
    assert "distinct canonical HTTPS origin" in result.stderr
    assert not (destination / "gateway.json").exists()


def test_connect_portal_does_not_silently_enable_gateway(installation):
    _, destination, run = installation
    result = run("full", {"FLUXOMNI_CONNECT_PORTAL_ORIGIN": "https://connect.example"})
    assert result.returncode != 0
    assert "supply Connect gateway verification keys" in result.stderr
    assert not (destination / "gateway.json").exists()


def test_connect_portal_update_rolls_back_when_compose_validation_fails(installation):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    })
    assert result.returncode == 0, result.stdout + result.stderr
    path = destination / "gateway.json"
    original = path.read_bytes()
    (destination / "docker-compose.override.yml").write_text(
        "services:\n  frontend:\n    environment:\n      FLUXOMNI_MCP_PROXY_PATHS: /wrong\n"
    )
    result = run("full", {"FLUXOMNI_CONNECT_PORTAL_ORIGIN": "https://connect.example"})
    assert result.returncode != 0
    assert "must retain /mcp-gateway/*" in result.stderr
    assert path.read_bytes() == original
    assert not list(destination.glob("gateway.json.*"))


@pytest.mark.parametrize("target_exists", [False, True])
def test_connect_portal_rejection_preserves_gateway_symlink(installation, target_exists):
    _, destination, run = installation
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
    })
    assert result.returncode == 0, result.stdout + result.stderr
    path = destination / "gateway.json"
    original = path.read_bytes()
    target = destination.parent / "operator-gateway.json"
    if target_exists:
        target.write_bytes(original)
    path.unlink()
    path.symlink_to(target)
    result = run("full", {"FLUXOMNI_CONNECT_PORTAL_ORIGIN": "https://connect.example"})
    assert result.returncode != 0
    assert "restore gateway.json" in result.stderr
    assert path.is_symlink() and path.readlink() == target
    if target_exists:
        assert target.read_bytes() == original
    else:
        assert not target.exists()


def test_connect_reports_missing_python_before_writing_gateway(installation):
    _, destination, run = installation
    hook = destination.parent / "missing-python.sh"
    hook.write_text('''command() {
  if [ "$#" -eq 2 ] && [ "$1" = -v ] && [ "$2" = python3 ]; then return 1; fi
  builtin command "$@"
}
''')
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://installation.example",
        "FLUXOMNI_CONNECT_GATEWAY_KEY_ID": "staging-key",
        "FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY": "A" * 43,
        "BASH_ENV": str(hook),
    })
    assert result.returncode != 0
    assert "required command 'python3' was not found" in result.stdout
    assert "distinct canonical HTTPS origin" not in result.stderr
    assert not (destination / "gateway.json").exists()


@pytest.mark.parametrize("target,arguments,suggestion", [
    ("full", ["--capacity-upgrade"], "install.sh full --capacity-upgrade drained"),
    ("media-node", ["--capacity-upgrade", "--confirm-control-plane-ready"], "--capacity-upgrade node --confirm-control-plane-ready"),
    ("full", ["--capacity-upgrade", "full"], "install.sh full --capacity-upgrade drained"),
])
def test_missing_capacity_mode_names_the_modes_and_suggests_one(installation, target, arguments, suggestion):
    _, destination, run = installation
    result = run(target, arguments=arguments)
    assert result.returncode == 1
    assert "needs one mode: initial, drained, or node" in result.stderr
    assert suggestion in result.stderr
    assert not destination.exists()


def test_unknown_capacity_mode_is_named(installation):
    _, destination, run = installation
    result = run("full", arguments=["--capacity-upgrade", "later"])
    assert result.returncode == 1
    assert "unknown capacity upgrade mode 'later'" in result.stderr
    assert not destination.exists()


def test_missing_install_shows_checked_folder_and_the_other_install(installation, tmp_path):
    _, _, run = installation
    home = tmp_path / "home"
    (home / "fluxomni").mkdir(parents=True)
    (home / "fluxomni" / ".env").write_text("FLUXOMNI_VERSION=26.4.0\n")
    (home / "fluxomni" / "docker-compose.yml").write_text("services: {}\n")
    missing = home / "fluxomni-media-node"
    result = run("media-node", {"HOME": str(home), "FLUXOMNI_DIR": str(missing), "DOCKER_CONFIG": os.path.expanduser("~/.docker")},
                 ["--capacity-upgrade", "node", "--confirm-control-plane-ready"])
    assert result.returncode == 1
    assert f"Checked {missing}" in result.stderr
    assert f"A full install exists at {home / 'fluxomni'}" in result.stderr


def test_preparation_only_rerun_points_to_fluxomnictl(installation):
    _, destination, run = installation
    assert run("full").returncode == 0
    limits = {"FLUXOMNI_PREPARATION_CGROUP_ENABLED": "1", "FLUXOMNI_PREPARATION_CPU_MILLICORES": "500"}
    result = run("full", limits, [])
    assert result.returncode == 1
    assert "fluxomnictl preparation enable|set|disable" not in result.stderr
    assert "bash install.sh full --capacity-upgrade drained" in result.stderr
    assert "fluxomnictl preparation check" in result.stderr
    assert "install.sh tools" in result.stderr
    plain = run("full", None, [])
    assert "fluxomnictl" not in plain.stderr
def test_install_places_fluxomnictl_on_the_bin_path_and_warns_when_not_on_path(installation, tmp_path):
    _, destination, run = installation
    bin_dir = tmp_path / "ctl-bin"
    result = run("full", {"FLUXOMNI_CTL_BIN_DIR": str(bin_dir), "FLUXOMNI_VERSION": "v26.4.0"})
    assert result.returncode == 0, result.stderr
    assert subprocess.check_output([bin_dir / "fluxomnictl", "--dir", destination, "check-support"], text=True)
    assert os.access(bin_dir / "fluxomnictl", os.X_OK)
    assert f"Installed fluxomnictl to {bin_dir}/fluxomnictl" in result.stdout
    assert f"{bin_dir} is not on PATH" in result.stderr
    covered = run("full", {"FLUXOMNI_CTL_BIN_DIR": str(bin_dir), "PATH": f"{bin_dir}:" + os.environ["PATH"]})
    assert "is not on PATH" not in covered.stderr


def test_old_release_without_the_tool_still_installs(installation, tmp_path):
    assets, _, run = installation
    (assets / "scripts" / "cli_release.py").unlink()
    result = run("full", {"FLUXOMNI_CTL_BIN_DIR": str(tmp_path / "ctl-bin")})
    assert result.returncode == 0, result.stderr
    assert "fluxomnictl is not published for this release" in result.stderr
    assert not (tmp_path / "ctl-bin/fluxomnictl").exists()


# @lat: [[installation#External S3]]
def test_full_install_external_s3_is_private_and_survives_upgrade(installation):
    _, destination, run = installation
    setup = subprocess.run(
        ["python3", str(ROOT / "scripts/fluxomnictl.py"), "--dir", str(destination),
         "configure-s3", "--region", "hel1", "--endpoint", "https://hel1.your-objectstorage.com",
         "--bucket", "demo"],
        env={**os.environ, "AWS_ACCESS_KEY_ID": "sample-key", "AWS_SECRET_ACCESS_KEY": "sample-secret"},
        capture_output=True, text=True,
    )
    assert setup.returncode == 0, setup.stderr
    for _ in range(2):
        result = run("full")
        assert result.returncode == 0, result.stdout + result.stderr
        services = json.loads((destination / "started.json").read_text())["services"]
        assert "garage" not in services and "garage-init" not in services
        control = services.pop("control-plane")["environment"]
        assert "bucket=demo" in control["FLUXOMNI_STORAGE_BACKEND"]
        assert control["AWS_SECRET_ACCESS_KEY"] == "sample-secret"
        assert "sample-secret" not in json.dumps(services) + (destination / ".env").read_text()
        assert "sample-secret" not in result.stdout + result.stderr
    (destination / "object-storage/external.env").unlink()
    assert run("full").returncode != 0


def test_full_install_rejects_stale_hls_before_reporting_success(installation):
    _, _, run = installation
    result = run("full", {"TEST_HLS_ROOT_CHANGED": "1"})
    assert result.returncode != 0
    assert "HLS cache" in result.stderr
    assert "Fluxomni is ready" not in result.stdout


# @lat: [[installation#Runtime bind preparation]]
@pytest.mark.parametrize("target", ["full", "media-node"])
def test_custom_data_binds_ready_before_pull(installation, target):
    _, destination, run = installation
    control = destination.parent / "custom control"
    settings = {
        "FLUXOMNI_CONTROL_PLANE_DATA_DIR": str(control),
        "FLUXOMNI_MEDIA_NODE_DATA_DIR": "./storage/node",
        "FLUXOMNI_OBJECT_STORAGE_DATA_DIR": "./storage/garage",
        "TEST_PULL_FAIL": "1",
    }
    assert run(target, settings).returncode != 0
    assert (destination / "storage/node/dvr").is_dir()
    assert (destination / "storage/node/srs-http").is_dir()
    assert (control / "state.db").exists() == (target == "full")
    assert (destination / "storage/garage").is_dir() == (target == "full")
    assert not (destination / "data/state.db").exists()


def test_discovery_rolls_back_if_compose_rejects_gateway(installation):
    _, destination, run = installation
    destination.mkdir(exist_ok=True)
    override = destination / "docker-compose.override.yml"
    override.write_text("services:\n  control-plane:\n    environment:\n      FLUXOMNI_MCP_GATEWAY_CONFIG: /other.json\n")
    result = run("full", {
        "FLUXOMNI_PUBLIC_URL": "https://studio.example.org",
        "TEST_DISCOVERY": json.dumps({"keyId": "pin", "publicKey": "A" * 43}),
    })
    assert result.returncode != 0
    assert "must point to the installer gateway.json" in result.stderr
    assert override.exists()
    assert not (destination / "gateway.json").exists()
    assert not (destination / "compose.installer-connect.yml").exists()


@pytest.mark.parametrize("source", ["stdin", "file"])
def test_offline_admin_before_first_listener_and_unchanged_upgrade(installation, source):
    import hashlib

    assets, destination, run = installation
    secret = "  pässword $ !  \r\n"
    settings = {"TEST_AUTH": "supported", "FLUXOMNI_VERSION": "edge", "FLUXOMNI_REPO_RAW": ""}
    args = ["--admin-password-" + source]
    if source == "file":
        path = assets.parent / "private"
        path.write_text(secret)
        path.chmod(0o600)
        args.append(str(path))
    result = run("full", settings, args, password=secret if source == "stdin" else None, piped=source == "file")
    assert result.returncode == 0, result.stdout + result.stderr
    log = assets.parent / "docker.jsonl"
    events = [json.loads(line) for line in log.read_text().splitlines()]
    check, create = [i for i, event in enumerate(events) if "bootstrap-password" in event]
    assert events[check][-1] == "--check" and events[create][-1] == "--password-stdin"
    assert max(i for i, event in enumerate(events) if "--mount" in event) < check < create
    assert create < min(i for i, event in enumerate(events) if event[:2] == ["compose", "up"])
    assert "pässword" not in result.stdout + result.stderr + log.read_text()
    assert all("pässword".encode() not in file.read_bytes() for file in destination.rglob("*") if file.is_file())
    log.write_text("")
    repeat = run("full", settings)
    assert repeat.returncode == 0, repeat.stdout + repeat.stderr
    assert "bootstrap-password" not in log.read_text()
    with sqlite3.connect(destination / "data/state.db") as db:
        assert db.execute("SELECT hash FROM users").fetchall() == [(hashlib.sha256(secret.encode()).hexdigest(),)]


@pytest.mark.parametrize("case", ["missing", "short", "public", "check", "legacy", "bad-create", "failed"])
def test_offline_admin_fails_closed(installation, case):
    assets, destination, run = installation
    settings = {"TEST_AUTH": "supported", "FLUXOMNI_VERSION": "edge"}
    args = ["--admin-password-stdin"]
    if case in ("missing", "short"):
        settings["FLUXOMNI_INSTALL_MODE"] = "personal"
    if case == "missing":
        args = []
    elif case == "public":
        file = assets.parent / "public"
        file.write_text("invalid-permissions")
        file.chmod(0o644)
        args = ["--admin-password-file", str(file)]
    elif case in ("check", "legacy"):
        settings["TEST_CHECK"] = "0" if case == "check" else "11"
    elif case == "bad-create":
        settings["TEST_CREATE"] = "11"
    elif case == "failed":
        settings["TEST_AUTH"] = "failed"
        args = []
    result = run("full", settings, args, password="tiny" if case == "short" else "my-secret")
    assert result.returncode != 0
    assert "my-secret" not in result.stdout + result.stderr
    assert not (destination / "started.json").exists()
    assert '["compose", "up"' not in (assets.parent / "docker.jsonl").read_text()
    if case in ("missing", "short"):
        assert (destination / ".install-mode").read_text().strip() == "personal"
        retry = run("full", settings, ["--admin-password-stdin"], password="my-secret")
        assert retry.returncode == 0, retry.stdout + retry.stderr


@pytest.mark.parametrize("mode", ["legacy", "old-edge", "existing", "oidc"])
def test_offline_admin_selection(installation, mode):
    assets, destination, run = installation
    settings = {"TEST_AUTH": "supported", "FLUXOMNI_VERSION": "edge"}
    if mode == "oidc":
        destination.mkdir()
        (destination / "docker-compose.override.yml").write_text(
            "services:\n  control-plane:\n    environment:\n      FLUXOMNI_OIDC_CONFIG: /issuer.json\n")
    elif mode == "existing":
        settings["TEST_CHECK"] = "10"
    else:
        settings["TEST_AUTH"] = mode
    result = run("full", settings)
    assert result.returncode == 0, result.stdout + result.stderr
    log = (assets.parent / "docker.jsonl").read_text()
    assert ("bootstrap-password" in log) == (mode == "existing")
    assert "--password-stdin" not in log


def test_offline_admin_retry_after_start_failure(installation):
    assets, destination, run = installation
    settings = {"TEST_AUTH": "supported", "FLUXOMNI_VERSION": "edge"}
    result = run("full", {**settings, "TEST_START_FAIL": "1"}, ["--admin-password-stdin"], password="my-secret")
    assert result.returncode != 0 and (destination / ".admin-pending").exists()
    retry = run("full", {**settings, "TEST_CHECK": "10"}, arguments=[])
    assert retry.returncode == 0, retry.stdout + retry.stderr
    assert (assets.parent / "docker.jsonl").read_text().count("--password-stdin") == 1
    assert not (destination / ".admin-pending").exists()


@pytest.mark.parametrize("interface", ["unknown", "unknown-auth", "incomplete", "truncated"])
def test_offline_admin_unknown_interface_never_starts(installation, interface):
    assets, destination, run = installation
    result = run("full", {"TEST_AUTH": interface, "FLUXOMNI_VERSION": "edge"})
    assert result.returncode != 0 and ("Unknown" in result.stderr or "Incomplete" in result.stderr)
    log = (assets.parent / "docker.jsonl").read_text()
    assert "bootstrap-password" not in log and '["compose", "up"' not in log
    assert not (destination / "started.json").exists()


def test_offline_admin_rejects_public_fifo_before_reading(installation):
    assets, destination, run = installation
    fifo = assets.parent / "public.fifo"
    os.mkfifo(fifo)
    fifo.chmod(0o666)
    data = os.urandom(16).hex().encode()
    with open(fifo, "r+b", buffering=0) as pipe:
        pipe.write(data)
        result = run("full", {"TEST_AUTH": "supported"}, ["--admin-password-stdin"], stdin=pipe)
        assert result.returncode != 0 and "owned private pipe" in result.stderr
        os.set_blocking(pipe.fileno(), False)
        assert pipe.read(len(data)) == data
    assert not (destination / "started.json").exists()
    assert "--password-stdin" not in (assets.parent / "docker.jsonl").read_text()


@pytest.mark.parametrize("target", ["full", "media-node"])
def test_observability_installer(installation, target):
    assets, destination, run = installation
    options = {"FLUXOMNI_VERSION": "v26.4.2", "FLUXOMNI_REPO_RAW": "https://assets.invalid/v26.4.2"}
    enable = ["--observability", "on"]
    disable = ["--observability", "off"]
    active = destination / ".observability/active.json"

    def launch(args):
        result = run(target, options, args, piped=True)
        assert result.returncode == 0, result.stdout + result.stderr

    # Exercise both fresh paths and toggling an existing install.
    if target == "media-node":
        launch([])
        assert not active.exists() and not (destination / "metrics.json").exists()
    launch(enable)
    metrics = json.loads((destination / "metrics.json").read_text())
    assert set(metrics["services"]) == {"collector", "proxy"}
    collector = metrics["services"]["collector"]
    proxy = metrics["services"]["proxy"]
    assert "ports" not in collector
    assert set(collector["networks"]) == {"metrics"}
    assert metrics["networks"]["metrics"]["internal"]
    assert metrics["networks"]["metrics"]["driver_opts"]["com.docker.network.bridge.gateway_mode_ipv4"] == "isolated"
    assert proxy["ports"][0]["host_ip"] == "127.0.0.1"
    assert proxy["ports"][0]["published"] == "9817"
    for service in (collector, proxy):
        assert all(v["read_only"] for v in service["volumes"])
        assert service["cap_drop"] == ["ALL"] and service["read_only"]
        assert service["environment"]["HTTP_PROXY"] == ""
        assert service["environment"]["HTTPS_PROXY"] == ""
        assert service["user"] == f"{os.getuid()}:{os.getgid()}"
    assert len(proxy["volumes"]) == 1
    assert "test-token" not in str(metrics) and "node-secrets" not in str(metrics)
    mounts = {v["target"]: v for v in collector["volumes"]}
    assert ("/relay" in mounts) == (target == "full")
    assert mounts["/cache"]["type"] == ("volume" if target == "full" else "bind")
    assert collector["environment"]["INSTALL_TARGET"] == target
    env_before = (destination / ".env").read_bytes()
    before = active.read_bytes()
    launch(enable)
    assert active.read_bytes() == before
    assert (destination / ".env").read_bytes() == env_before

    # Force a bundle change and a failed update, then verify rollback.
    revision = active.parent / json.loads(before)["revision"]
    (revision / "collector.py").write_text("# previous version")
    (destination / "fail-metrics-once").touch()
    result = run(target, options, enable, piped=True)
    assert result.returncode != 0
    assert active.read_bytes() == before
    assert not (destination / "fail-metrics-once").exists()
    assert len(list(active.parent.glob("tmp*"))) == 1
    assert json.loads((destination / "metrics.json").read_text()) == metrics

    launch(None)  # Standard capacity upgrade retains monitoring and refreshes assets.
    assert active.read_bytes() != before and not revision.exists()
    assert "FLUXOMNI_OTLP_ENDPOINT=" not in (destination / ".env").read_text()
    # An old launcher seeing newer assets refuses enable, but can always stop locally.
    source = assets / "observability/collector.py"
    original = source.read_bytes()
    source.write_text("# unverified")
    saved = active.read_bytes()
    rejected = run(target, options, enable, piped=True)
    assert rejected.returncode != 0 and "do not match" in rejected.stderr
    rejected = run(target, options, None, piped=True)
    assert rejected.returncode != 0 and "do not match" in rejected.stderr
    assert active.read_bytes() == saved
    source.write_bytes(original)
    offline = {**options, "TEST_OFFLINE": "1"}
    ledger = assets.parent / "docker.jsonl"
    offset = ledger.stat().st_size
    record = json.loads(saved)
    active.write_text(json.dumps({k: v for k, v in record.items() if k != "compose_sha256"}))
    missing = active.read_bytes()
    assert run(target, offline, disable, piped=True).returncode != 0
    assert run(target, options, enable, piped=True).returncode != 0
    assert active.read_bytes() == missing
    active.write_bytes(saved)
    remote = {**offline, "TEST_DOCKER_ENDPOINT": "tcp://remote.invalid:2375"}
    assert run(target, remote, disable, piped=True).returncode != 0
    active.write_text(json.dumps({**record, "project": "other-observability"}))
    assert run(target, offline, disable, piped=True).returncode != 0
    active.write_bytes(saved)
    compose = active.parent / record["revision"] / "compose.yaml"
    trusted = compose.read_bytes()
    compose.write_text("# tampered")
    assert run(target, offline, disable, piped=True).returncode != 0
    compose.write_bytes(trusted)
    stop_failure = destination / "fail-stop"
    stop_failure.touch()
    assert run(target, offline, disable, piped=True).returncode != 0
    assert active.read_bytes() == saved
    stop_failure.unlink()
    assert run(target, offline, disable, piped=True).returncode == 0
    launch(disable)
    assert not active.exists()
    commands = [json.loads(line) for line in ledger.read_bytes()[offset:].splitlines()]
    changes = [cmd for cmd in commands if set(cmd) & {"up", "down", "stop", "restart"}]
    assert len(changes) == 2
    assert all(cmd[-1] == "down" and cmd[cmd.index("-p")+1] == record["project"] for cmd in changes)
    assert not (assets.parent / "unexpected-download").exists()

    # Simulate interruption after persisting the first record and failed cleanup.
    (destination / "fail-metrics-once").touch()
    stop_failure.touch()
    assert run(target, options, enable, piped=True).returncode != 0 and active.exists()
    stop_failure.unlink()
    (destination / ".install-pending").touch()
    assert run(target, offline, disable, piped=True).returncode == 0
    (destination / ".install-pending").unlink()
    assert not active.exists() and not (assets.parent / "unexpected-download").exists()
    assert (destination / "data/videos").is_dir()
    assert "observability" not in (destination / "docker-compose.yml").read_text()

    (assets / "observability/collector.py").write_text("# unverified")
    rejected = run(target, options, enable, piped=True)
    assert rejected.returncode != 0 and "do not match" in rejected.stderr
    assert not active.exists()


@pytest.mark.parametrize("target", ["full", "media-node"])
def test_observability_existing_install_umask(installation, target):
    assets, destination, run = installation
    compose = "docker-compose.yml" if target == "full" else "docker-compose.media-node.yml"
    destination.mkdir()
    shutil.copyfile(assets / compose, destination / "docker-compose.yml")
    (destination / ".env").write_text("FLUXOMNI_VERSION=v26.4.2\n")
    for name in ("videos", "dvr", "srs-http"):
        (destination / "data" / name).mkdir(parents=True)

    active = destination / ".observability/active.json"
    previous = os.umask(0o002)
    try:
        enabled = run(target, {}, ["--observability", "on"], piped=True)
        assert enabled.returncode == 0, enabled.stdout + enabled.stderr
        mode = active.stat().st_mode & 0o777
        disabled = run(target, {"TEST_OFFLINE": "1"}, ["--observability", "off"], piped=True)
        assert disabled.returncode == 0, f"mode {mode:04o}: {disabled.stderr}"
        assert mode == 0o600 and not active.exists()
    finally:
        os.umask(previous)
