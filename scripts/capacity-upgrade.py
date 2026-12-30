#!/usr/bin/env python3
"""Verify and execute an explicit local capacity-ledger maintenance window.

Maintenance reads SQLite through its normal WAL-aware connection.
On a fresh install only, Core can initialize SQLite and create the first Admin. External
execution shutdown is an operator assertion, not inferred from liveness.
"""

import argparse
import getpass
import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
import warnings
from contextlib import closing
from pathlib import Path, PurePosixPath


class UpgradeError(Exception):
    """A safe, credential-free maintenance failure."""


def document(raw):
    try:
        value = json.loads(raw)
    except (ValueError, TypeError) as error:
        raise UpgradeError("Invalid JSON in maintenance evidence") from error
    if not isinstance(value, dict):
        raise UpgradeError("Maintenance evidence must be an object")
    return value


def database_path(service):
    """Resolve only the supported unambiguous local SQLite bind."""
    if service.get("command") or service.get("entrypoint"):
        raise UpgradeError("Custom control-plane command/entrypoint requires manual maintenance")
    environment = service.get("environment", {})
    if not isinstance(environment, dict) or any(k.startswith("FLUXOMNI_DB_") for k in environment):
        raise UpgradeError("Unsupported control-plane database configuration")
    root = environment.get("FLUXOMNI_APP_ROOT")
    if not isinstance(root, str) or not root.startswith("/") or ".." in PurePosixPath(root).parts:
        raise UpgradeError("An absolute control-plane app root is required")
    target = PurePosixPath(root) / "state.db"
    covering = []
    for mount in service.get("volumes", []):
        destination = mount.get("target", "")
        if not destination or ".." in PurePosixPath(destination).parts:
            raise UpgradeError("Invalid control-plane mount")
        destination = PurePosixPath(destination)
        if target == destination or destination in target.parents:
            covering.append(mount)
    if len(covering) != 1 or covering[0].get("type") != "bind":
        raise UpgradeError("One local directory bind must own control-plane SQLite")
    mount = covering[0]
    source = Path(mount.get("source", ""))
    if not source.is_absolute() or mount.get("read_only"):
        raise UpgradeError("A local writable control-plane data bind is required")
    path = source / str(target.relative_to(PurePosixPath(mount["target"])))
    for part in [path, *path.parents]:
        if part.is_symlink():
            raise UpgradeError("Symlinked control-plane storage requires manual maintenance")
    return path


# @lat: [[installation#Capacity ledger evidence]]
def read_ledger(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise UpgradeError("Existing control-plane SQLite database is required")
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as connection:
            connection.execute("BEGIN")
            tables = {
                name for (name,) in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name IN ('execution_control', 'capacity_claims')"
                )
            }
            if tables:
                if tables != {"execution_control", "capacity_claims"}:
                    raise UpgradeError("Incomplete capacity ledger schema")
                rows = connection.execute(
                    "SELECT singleton, capacity_initialized FROM execution_control"
                ).fetchall()
                if rows not in ([(1, 0)], [(1, 1)]):
                    raise UpgradeError("Invalid capacity initialization marker")
                initialized = bool(rows[0][1])
                has_claims = connection.execute(
                    "SELECT EXISTS(SELECT 1 FROM capacity_claims)"
                ).fetchone()[0] == 1
            else:
                rows = connection.execute(
                    "SELECT payload FROM assignment_snapshots "
                    "WHERE assignment_snapshot_id = 'current' AND snapshot_key = 'current'"
                ).fetchall()
                if len(rows) != 1:
                    raise UpgradeError("Exactly one current assignment snapshot is required")
                snapshot = document(rows[0][0])
                initialized = snapshot.get("capacity_initialized", False)
                if not isinstance(initialized, bool):
                    raise UpgradeError("Invalid capacity initialization marker")
                # Older snapshots omit the field when no claims exist.
                claims = snapshot.get("capacity_reservations", [])
                if not isinstance(claims, list) or any(not isinstance(claim, dict) for claim in claims):
                    raise UpgradeError("Invalid capacity reservation ledger")
                has_claims = bool(claims)
            routes = [document(row[0]) for row in connection.execute("SELECT payload FROM restreams")]
    except sqlite3.Error as error:
        raise UpgradeError("Unable to read the control-plane capacity ledger") from error
    # For a stopped/drained boundary require no claims at all. Do not reinterpret
    # unknown claim schemas as empty demand.
    for route in routes:
        if not isinstance(route.get("enabled"), bool):
            raise UpgradeError("Unknown persisted route enabled state")
    return initialized, has_claims, routes


def require_mode(path, mode):
    initialized, has_claims, routes = read_ledger(path)
    if mode == "initial":
        if initialized:
            raise UpgradeError("Ledger is already initialized; use a drained upgrade")
    elif not initialized or has_claims or any(route["enabled"] for route in routes):
        raise UpgradeError("Disable all routes and wait for zero reservations before a drained upgrade")


def require_compatible_node_labels(path):
    """Refuse persisted labels the candidate cannot deserialize, without rewriting rows."""
    invalid = []
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as connection:
            connection.execute("BEGIN")
            columns = {row[1] for row in connection.execute("PRAGMA table_info(media_nodes)")}
            if not columns:
                return  # Older databases do not have the relational projection.
            id_column = "media_node_id" if "media_node_id" in columns else "NULL"
            for node_id, raw in connection.execute(f"SELECT {id_column}, payload FROM media_nodes"):
                node = document(raw)
                node_id = node_id or node.get("id") or node.get("node_id") or "unknown"
                labels = node.get("labels", [])
                if not isinstance(labels, list) or any(not isinstance(label, str) for label in labels):
                    raise UpgradeError(f"Invalid persisted labels for media node {node_id!r}")
                lengths = [len(label) for label in labels if not 1 <= len(label) <= 70 or "," in label
                           or any(unicodedata.category(char) == "Cc" for char in label)]
                if lengths:
                    invalid.append(f"media node {node_id!r}: label lengths {', '.join(map(str, lengths))}")
    except sqlite3.Error as error:
        raise UpgradeError("Unable to read persisted media-node labels") from error
    if invalid:
        raise UpgradeError(
            "v26.4.1 cannot load these media-node rows (" + "; ".join(invalid) + "). "
            "Labels must be 1–70 characters without commas or control characters. "
            "The fingerprint belongs in the toolchain field, not in labels"
        )


class Docker:
    def __init__(self, prefix, timeout):
        self.prefix = prefix
        self.timeout = timeout

    def run(self, *args, timeout=60, include_stderr=False):
        try:
            result = subprocess.run(
                [*self.prefix, *args], stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT if include_stderr else subprocess.PIPE,
                text=True, errors="replace", timeout=timeout, check=False, stdin=subprocess.DEVNULL,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise UpgradeError("Docker maintenance operation unavailable or timed out") from error
        if result.returncode:
            # Raw Docker output can include rendered environment secrets.
            raise UpgradeError("Docker maintenance operation failed: " + " ".join(args[:2]))
        return result.stdout

    def compose(self, *args, timeout=60, include_stderr=False):
        # Make inactive automatic updaters visible for inspection and stopping.
        # Every start below names services explicitly and excludes Watchtower.
        return self.run("compose", "--profile", "auto-update", *args, timeout=timeout, include_stderr=include_stderr)

    def stop_disabled_overlay(self, service):
        owner = self.compose("ps", "--all", "--quiet", "control-plane").split()
        if len(owner) != 1:
            raise UpgradeError("Cannot identify Compose project for overlay shutdown")
        project = self.run("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}', owner[0]).strip()
        if not project or project == "<no value>":
            raise UpgradeError("Missing Compose project label for overlay shutdown")
        ids = self.run(
            "ps", "--quiet", "--filter", f"label=com.docker.compose.project={project}",
            "--filter", f"label=com.docker.compose.project.working_dir={Path.cwd().resolve()}",
            "--filter", f"label=com.docker.compose.service={service}",
        ).split()
        if ids:
            self.run("stop", "--time", "30", *ids)

    def config(self):
        return document(self.compose("config", "--format", "json"))

    def owner(self):
        ids = self.compose("ps", "--all", "--quiet", "control-plane").split()
        if len(ids) != 1:
            raise UpgradeError("Exactly one existing control-plane container is required")
        try:
            owners = json.loads(self.run("inspect", ids[0]))
            owner = owners[0]
        except (ValueError, IndexError, TypeError) as error:
            raise UpgradeError("Invalid control-plane inspection") from error
        if len(owners) != 1:
            raise UpgradeError("Ambiguous control-plane owner")
        environment = dict(item.split("=", 1) for item in owner["Config"]["Env"] if "=" in item)
        if "--app-root" in " ".join(owner["Config"].get("Cmd") or []):
            raise UpgradeError("Custom app-root argument requires manual maintenance")
        mounts = [
            {"type": m["Type"], "source": m["Source"], "target": m["Destination"], "read_only": not m["RW"]}
            for m in owner["Mounts"]
        ]
        return database_path({"environment": environment, "volumes": mounts}), environment

    def deployment_check(self, request):
        return document(self.compose(
            "exec", "-T", "control-plane", "fluxomni-control-plane",
            "deployment-check", json.dumps(request), timeout=15,
        ))

    def api_ready(self, node_id):
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                ready = self.deployment_check({"op": "ready"})
                if type(ready.get("version")) is not int or ready["version"] != 1:
                    raise UpgradeError("Unsupported deployment protocol")
                # The node operation builds the fleet admission projection.
                # A new node may not have registered yet while execution is stopped.
                node = self.deployment_check({"op": "node", "node": node_id})
                if node and node.get("id") != node_id:
                    raise UpgradeError("Unexpected deployment node")
                status = document(self.compose(
                    "exec", "-T", "control-plane", "curl", "--fail", "--silent",
                    "--max-time", "5", "--max-filesize", "4096",
                    "http://127.0.0.1:80/api/auth/status", timeout=10,
                ))
                if type(status.get("authRequired")) is not bool:
                    raise UpgradeError("Invalid authentication status")
                return
            except UpgradeError as error:
                if time.monotonic() >= deadline:
                    try:
                        logs = self.compose("logs", "--no-color", "--tail=80", "control-plane", timeout=10, include_stderr=True)
                    except UpgradeError:
                        logs = ""
                    detail = logs.strip()[-16000:] or "(no logs available)"
                    raise UpgradeError(
                        f"Control-plane admission API did not become ready. {error}\n"
                        f"Recent candidate control-plane logs:\n{detail}"
                    ) from None
                time.sleep(min(1, max(0, deadline - time.monotonic())))

    def start_control_plane(self, config, acknowledgement=False):
        if not acknowledgement:
            self.compose("up", "-d", "--no-deps", "--force-recreate", "control-plane")
            return
        # Rendered JSON binds project identity and all operator overrides. The
        # acknowledgement lives only in this private temporary Compose input.
        config = json.loads(json.dumps(config))
        config["services"]["control-plane"]["environment"]["FLUXOMNI_CAPACITY_UPGRADE_STOPPED"] = "true"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", prefix=".capacity-upgrade-", dir=".") as temporary:
            json.dump(config, temporary)
            temporary.flush()
            self.run("compose", "-f", temporary.name, "up", "-d", "--no-deps", "--force-recreate", "control-plane")

    def stopped(self, service, *, require_owner=False):
        ids = self.compose("ps", "--all", "--quiet", service).split()
        if require_owner and len(ids) != 1:
            raise UpgradeError("Missing or ambiguous migration container")
        for container_id in ids:
            values = json.loads(self.run("inspect", container_id))
            if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], dict):
                raise UpgradeError("Invalid execution container inspection")
            state = values[0].get("State", {})
            if require_owner and state.get("Status") != "exited":
                raise UpgradeError("Expected an exited migration container")
            if state.get("Running") is not False:
                raise UpgradeError("Execution container has not stopped")


def require_unused_garage(path):
    if not path.is_file():
        raise UpgradeError("Cannot verify Garage references. Keep Garage enabled")
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            uses_storage = db.execute("""
                SELECT 1 FROM files
                WHERE json_extract(payload, '$.artifact.location.location_type') = 'ObjectStorage'
                   OR json_extract(payload, '$.artifact.lookup.object_key') GLOB 'sources/*'
                LIMIT 1
            """).fetchone()
    except sqlite3.Error as error:
        raise UpgradeError("Cannot verify Garage references. Keep Garage enabled") from error
    if uses_storage:
        raise UpgradeError("The library still uses object storage. Migrate the objects before disabling Garage")


def isolate_restored_hls(data, node):
    """Keep generated HLS and its old ownership proof together outside the HTTP root."""
    ledger = data / "hls-ownership.json"
    root = data / "srs-http"
    if not ledger.exists() and not ledger.is_symlink():
        return
    app = "/app/fluxomni-data"
    env = node.get("environment", {})
    if (env.get("FLUXOMNI_APP_ROOT") != app or env.get("FLUXOMNI_SRS_HTTP_DIR") != app + "/srs-http"
            or node.get("command") or node.get("entrypoint")):
        return
    binds = [m for m in node.get("volumes", []) if m.get("target") == app]
    if len(binds) != 1 or binds[0].get("type") != "bind" or binds[0].get("source") != str(data):
        return
    if any(m.get("target", "").startswith((app + "/srs-http", app + "/hls-ownership.json"))
           for m in node["volumes"]):
        raise UpgradeError("Custom HLS mounts require manual recovery")
    if ledger.is_symlink() or not ledger.is_file() or root.is_symlink() or root.is_mount():
        raise UpgradeError("Unsafe HLS paths require manual recovery")
    record = document(ledger.read_text())
    if (record.get("version") != 1 or not isinstance(record.get("entries"), list)
            or any(type(record.get(key)) is not int for key in ("device", "inode"))):
        raise UpgradeError("Invalid HLS ownership record")
    if root.exists():
        if not root.is_dir():
            raise UpgradeError("Expected an HLS directory")
        current = root.stat()
        if (record["device"], record["inode"]) == (current.st_dev, current.st_ino):
            return
    saved = Path(tempfile.mkdtemp(prefix=".restored-hls-", dir=data))
    if root.exists():
        root.rename(saved / root.name)
    ledger.rename(saved / ledger.name)
    print(f"Archived restored HLS cache and ownership record in {saved.name}", file=sys.stderr)


# @lat: [[installation#Capacity upgrade service ordering]]
def maintenance(docker, mode, expected_path, migration_verifier=None):
    if migration_verifier is not None and (mode != "drained" or Path(expected_path) != Path.cwd() / "data/state.db"):
        raise UpgradeError("Migration verification requires the drained installation database")
    execution_stopped = False
    control_plane_stopped = False
    temporary_control_plane = False
    migration_pending = migration_verifier is not None
    try:
        config = docker.config()
        services = config.get("services", {})
        path = database_path(services.get("control-plane", {}))
        node_id = services["media-node"].get("environment", {}).get("FLUXOMNI_MEDIA_NODE_ID", "media-node-1")
        actual_path, environment = docker.owner()
        if path != actual_path or str(path) != expected_path:
            raise UpgradeError("Control-plane storage changed; explicit manual migration is required")
        if mode != "initial" and "FLUXOMNI_CAPACITY_UPGRADE_STOPPED" in environment:
            raise UpgradeError("Remove the raw runtime acknowledgement before maintenance")
        require_mode(path, mode)
        require_compatible_node_labels(path)
        controllers = [s for s in ("watchtower", "frontend") if s in services]
        if controllers:
            docker.compose("stop", "--timeout", "30", *controllers)
        if mode == "drained":
            docker.compose("stop", "--timeout", "30", "control-plane")
            control_plane_stopped = True
            # Freeze durable writes, then confirm there was no growth after the
            # online preflight. Keep old execution available for proof on refusal.
            require_mode(path, mode)
            if os.environ.get("FLUXOMNI_UPGRADE_GARAGE") == "off":
                require_unused_garage(path)
        docker.compose("stop", "--timeout", "30", "media-node")
        execution_stopped = True
        docker.stopped("media-node")
        if not control_plane_stopped:
            docker.compose("stop", "--timeout", "30", "control-plane")
            control_plane_stopped = True
            require_mode(path, mode)
            if os.environ.get("FLUXOMNI_UPGRADE_GARAGE") == "off":
                require_unused_garage(path)
        require_compatible_node_labels(path)
        if mode == "drained":
            isolate_restored_hls(path.parent, services["media-node"])
        for toggle, service in (("FLUXOMNI_UPGRADE_GARAGE", "garage"), ("FLUXOMNI_UPGRADE_HTTPS", "caddy")):
            if os.environ.get(toggle) == "off":
                if service in services:
                    raise UpgradeError(f"Cannot disable {service}: it remains in rendered Compose")
                docker.stop_disabled_overlay(service)
        if "garage" in services and "garage-init" in services:
            docker.compose("up", "-d", "--wait", "garage", timeout=150)
            docker.compose("run", "--rm", "--no-deps", "garage-init", timeout=120)
        temporary_control_plane = mode == "initial"
        docker.start_control_plane(config, acknowledgement=temporary_control_plane)
        docker.api_ready(node_id)
        actual_path, _ = docker.owner()
        if actual_path != path:
            raise UpgradeError("Candidate control-plane storage differs from the previous owner")
        docker.compose("stop", "--timeout", "30", "control-plane")
        temporary_control_plane = False
        if not read_ledger(path)[0]:
            raise UpgradeError("Candidate did not persist capacity initialization")
        if migration_verifier is not None:
            # The candidate has migrated SQLite. Both writers are still down.
            # A refusal must leave them stopped and the recovery marker intact.
            for service in ("control-plane", "media-node"):
                docker.stopped(service, require_owner=True)
            result = subprocess.run([sys.executable, migration_verifier, "verify"], check=False)
            if result.returncode:
                raise UpgradeError("Cold migration verification failed")
            for service in ("control-plane", "media-node"):
                docker.stopped(service, require_owner=True)
            migration_pending = False
        docker.start_control_plane(config)
        docker.api_ready(node_id)
        actual_path, environment = docker.owner()
        if actual_path != path or "FLUXOMNI_CAPACITY_UPGRADE_STOPPED" in environment:
            raise UpgradeError("Candidate retains the acknowledgement or uses different storage")
        docker.compose("up", "-d", "--no-deps", "media-node", *[s for s in controllers if s != "watchtower"], timeout=120)
        if "caddy" in services:
            docker.compose("up", "-d", "--no-deps", "caddy", timeout=120)
    except (UpgradeError, KeyError, TypeError, ValueError, OSError):
        if temporary_control_plane:
            try:
                docker.compose("stop", "--timeout", "30", "control-plane")
                docker.stopped("control-plane")
            except UpgradeError as error:
                raise UpgradeError("Unable to stop the temporary control plane; stop it manually before retry") from error
        if not migration_pending and not execution_stopped and control_plane_stopped:
            # No candidate has started and execution remains available to drain.
            docker.compose("start", "control-plane")
        raise
    finally:
        if migration_pending:
            # Ownership already changed. Never restart a predecessor or leave
            # a failed candidate writing. Attempt both stops independently.
            failed = []
            for service in ("control-plane", "media-node"):
                try:
                    docker.compose("stop", "--timeout", "30", service)
                    docker.stopped(service, require_owner=True)
                except (UpgradeError, KeyError, TypeError, ValueError, OSError):
                    failed.append(service)
            if failed:
                raise UpgradeError("Cannot confirm migration shutdown. Stop manually: "
                                   + ", ".join(failed) + ". Keep the cold backup")


def local_config(docker):
    if os.environ.get("DOCKER_HOST") or os.environ.get("COMPOSE_FILE") or os.environ.get("COMPOSE_PROFILES"):
        raise UpgradeError("Maintenance requires the local default Compose bundle")
    context = docker.run("context", "show").strip()
    endpoint = docker.run("context", "inspect", context, "--format", "{{.Endpoints.docker.Host}}").strip()
    if not endpoint.startswith("unix://"):
        raise UpgradeError("Maintenance requires a local Docker daemon")
    return docker.config()


def preflight(docker, mode):
    config = local_config(docker)
    service = config.get("services", {}).get("control-plane", {})
    if "FLUXOMNI_CAPACITY_UPGRADE_STOPPED" in service.get("environment", {}):
        raise UpgradeError("Remove the raw runtime acknowledgement from .env/Compose")
    path = database_path(service)
    actual_path, environment = docker.owner()
    if path != actual_path or (mode != "initial" and "FLUXOMNI_CAPACITY_UPGRADE_STOPPED" in environment):
        raise UpgradeError("Rendered storage/acknowledgement differs from the actual control plane")
    require_mode(path, mode)
    require_compatible_node_labels(path)
    return path



# @lat: [[installation#Incomplete fresh installation retries]]
def fresh_preflight(docker, target):
    config = local_config(docker)
    if docker.compose("ps", "--all", "--quiet").split():
        raise UpgradeError("Fresh retry has runtime containers; use maintenance or manual recovery")
    services = config.get("services", {})
    required = ["media-node"] if target == "media-node" else ["control-plane", "media-node"]
    for name in required:
        path = database_path(services.get(name, {}))
        if (target == "full" and ADMIN_PENDING.is_file() and not ADMIN_PENDING.is_symlink()
                and path == database_path(services["control-plane"]) and ADMIN_PENDING.read_text() == database_stamp(path)):
            continue
        if (path.exists() and (not path.is_file() or path.stat().st_size)) or any(
            Path(str(path) + suffix).exists() or Path(str(path) + suffix).is_symlink() for suffix in ("-wal", "-shm")
        ):
            raise UpgradeError("Fresh retry has durable state; use maintenance or manual recovery")


# @lat: [[installation#Incomplete fresh installation retries]]
ADMIN_PENDING = Path(".admin-pending")


def database_stamp(path):
    """Only allow retry against the unchanged files left by the offline check."""
    files = {}
    for suffix in ("", "-wal", "-shm"):
        file = Path(str(path) + suffix)
        if file.is_symlink():
            raise UpgradeError("Unsafe bootstrap storage")
        if file.exists():
            info = file.stat()
            files[str(file)] = [info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns]
    return json.dumps(files, sort_keys=True)


def remember_bootstrap(path):
    with tempfile.NamedTemporaryFile(mode="w", dir=".", delete=False) as marker:
        marker.write(database_stamp(path))
    os.replace(marker.name, ADMIN_PENDING)


def admin_password(source):
    if source == "prompt":
        if not sys.stderr.isatty():
            raise UpgradeError("Supply --admin-password-file or --admin-password-stdin")
        # Never allow getpass to fall back to an echoed read.
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                first = getpass.getpass("New password for admin: ")
                if first != getpass.getpass("Confirm password: "):
                    raise UpgradeError("Passwords do not match")
                return first.encode("utf-8")
            except (getpass.GetPassWarning, EOFError, UnicodeError) as error:
                raise UpgradeError("Cannot read a private password") from error
    if source == "stdin":
        fd = os.dup(0)
    else:
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if source == "stdin" and stat.S_ISFIFO(info.st_mode):
            # fstat also sees named FIFOs when redirected onto stdin.
            if info.st_uid != os.geteuid() or info.st_mode & 0o077:
                raise UpgradeError("Use an owned private pipe")
        elif (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
              or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
            raise UpgradeError("Use a private pipe or an owned 0600 regular file")
        # Core validates UTF-8, length, controls and optional LF/CRLF. Include
        # one extra byte so an oversized input cannot become a valid prefix.
        return stream.read(4099)


def first_admin(docker, source):
    service = docker.config()["services"]["control-plane"]
    env = service["environment"]
    if env.get("FLUXOMNI_OIDC_CONFIG"):
        if source != "prompt" or ADMIN_PENDING.exists():
            raise UpgradeError("Do not combine OIDC and password setup")
        return  # Core validates the issuer configuration before serving.
    command = [*docker.prefix, "compose", "run", "--rm", "--no-deps", "-T",
               "--entrypoint", "/usr/local/bin/fluxomni-primary", "control-plane"]

    def invoke(*args, data=b""):
        try:
            return subprocess.run([*command, *args], input=data, capture_output=True, timeout=120, check=False)
        except subprocess.TimeoutExpired as error:
            raise UpgradeError("Offline administrator setup timed out") from error

    def commands(*args):
        result = invoke(*args, "--help")
        lines = result.stdout.splitlines()
        # Parse only the Clap command table, never descriptions or option values.
        usage = [line for line in lines if line.startswith(b"Usage: ")]
        suffix = b" auth <COMMAND>" if args else b" [COMMAND]"
        if (result.returncode or len(usage) != 1 or not usage[0].endswith(suffix)
                or lines.count(b"Commands:") != 1 or lines.count(b"Options:") != 1):
            raise UpgradeError("Cannot determine control-plane capabilities")
        start, end = lines.index(b"Commands:"), lines.index(b"Options:")
        if not any(b"--help" in line.split() for line in lines[end + 1:]):
            raise UpgradeError("Incomplete control-plane help")
        # Clap indents commands by two spaces and wrapped descriptions further.
        return {line.split()[0] for line in lines[start + 1:end] if line.strip() and not line.startswith(b"   ")}

    # Stable v26.4.1 and early Edge have only auth. Later Edge added
    # deployment-check. Missing or unfamiliar commands never imply legacy.
    root = commands()
    stable = {b"auth", b"help"}
    edge = stable | {b"deployment-check"}
    if root not in (stable, edge):
        raise UpgradeError("Unknown control-plane commands")
    auth = commands("auth")
    recovery = {b"bootstrap-admin", b"recover-admin", b"help"}
    if auth == recovery:
        if source != "prompt" or ADMIN_PENDING.exists():
            raise UpgradeError("This image lacks offline password setup")
        print("Offline password setup unavailable. Keep the UI private until Admin sign-in is verified.")
        return
    if root != edge or auth != recovery | {b"bootstrap-password"}:
        raise UpgradeError("Unknown administrator commands")
    path = database_path(service)
    if docker.compose("ps", "--all", "--quiet").strip():
        raise UpgradeError("Existing containers require maintenance")
    if ADMIN_PENDING.exists() and ADMIN_PENDING.read_text() != database_stamp(path):
        raise UpgradeError("Bootstrap storage changed")
    action = ("auth", "bootstrap-password")
    status = invoke(*action, "--check").returncode
    if status == 20:
        # The check may have initialized SQLite before a missing or bad input.
        remember_bootstrap(path)
        status = invoke(*action, "--password-stdin", data=admin_password(source)).returncode
        if status == 0:
            print("Created administrator. Sign in as admin.")
            remember_bootstrap(path)
            return
    if status == 10:
        print("Existing administrator unchanged. No supplied password was verified.")
        if ADMIN_PENDING.exists():
            remember_bootstrap(path)
        return
    if status == 11:
        raise UpgradeError("Existing users or legacy credentials require operator review")
    if status == 12:
        raise UpgradeError("Missing or invalid administrator password")
    raise UpgradeError("Offline administrator setup failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["first-admin", "preflight", "run", "fresh-preflight", "check-garage"])
    parser.add_argument("--source", default="prompt")
    parser.add_argument("--mode", choices=["initial", "drained"])
    parser.add_argument("--target", choices=["full", "media-node"])
    parser.add_argument("--database")
    parser.add_argument("--migration-verifier")
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--docker", nargs="+", default=["docker"])
    args = parser.parse_args()
    if not 1 <= args.timeout <= 300:
        parser.error("timeout must be 1–300 seconds")
    prefix = args.docker
    docker = Docker(prefix or ["docker"], args.timeout)
    try:
        if args.action == "first-admin":
            first_admin(docker, args.source)
        elif args.action == "check-garage":
            require_unused_garage(Path(args.database or ""))
        elif args.action == "fresh-preflight":
            if not args.target:
                parser.error("fresh-preflight requires --target")
            fresh_preflight(docker, args.target)
        elif not args.mode:
            parser.error("maintenance requires --mode")
        elif args.action == "preflight":
            print(preflight(docker, args.mode))
        else:
            if not args.database:
                parser.error("run requires --database")
            maintenance(docker, args.mode, args.database, args.migration_verifier)
    except (UpgradeError, KeyError, TypeError, ValueError, OSError) as error:
        if args.action == "first-admin":
            message = str(error) if isinstance(error, UpgradeError) else "Cannot complete offline administrator setup"
            print(f"Error: {message}. Services were not started.", file=sys.stderr)
            return 1
        message = str(error) if isinstance(error, UpgradeError) else "Invalid maintenance evidence"
        print("Error: " + message + ". Execution is not automatically restored; retain data and follow the upgrade guide.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
