"""Cold migration of a root-managed installation, before replacing Compose files."""

import fcntl
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
from contextlib import closing
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

IMAGE = "python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df"
SECRETS = {
    "control-secrets": {"server.key", "server.crt", "credential-hashes.json"},
    "local-node-secrets": {"ca.crt", "credential"},
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*args, **kwargs):
    # Do not log rendered configuration or credential values.
    return subprocess.run(args, check=True, **kwargs)


def output(*args):
    return run(*args, stdout=subprocess.PIPE, text=True).stdout.strip()


def compose(*args):
    return output("docker", "compose", "--profile", "auto-update", *args)


def check_database(db, schema):
    require(db.execute(f"PRAGMA {schema}.integrity_check").fetchone() == ("ok",),
            "SQLite integrity check failed")
    require(db.execute(f"PRAGMA {schema}.foreign_key_check").fetchone() is None,
            "SQLite foreign key check failed")
    version = db.execute(f"PRAGMA {schema}.user_version").fetchone()[0]
    latest = db.execute(f"SELECT max(version) FROM {schema}.schema_migrations").fetchone()[0]
    require(version > 0 and version == latest, "Invalid SQLite migration history")
    return version


def verify_database(root, backup):
    # The control plane owns schema changes. Compare the cold copy in one read transaction.
    def uri(directory):
        path = directory / "data/state.db"
        require(not path.is_symlink() and path.is_file(), "Missing SQLite database")
        return path.as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri(root), uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("ATTACH ? AS original", (uri(backup / "install"),))
        db.execute("BEGIN")
        before = check_database(db, "original")
        after = check_database(db, "main")
        require(after >= before, "SQLite schema downgrade")
        for table, columns in (
            ("schema_migrations", "version, checksum"),
            ("users", "user_id, username, json_remove(payload, '$.last_login_at')"),
            ("node_credentials", "node_id, credential_id, token_hash"),
            ("media_nodes", "media_node_id"),
            ("restreams", "restream_id, owner_id"),
            ("settings", "settings_id, settings_key"),
            ("files", "file_id"),
        ):
            missing = db.execute(f"SELECT {columns} FROM original.{table} "
                                 f"EXCEPT SELECT {columns} FROM main.{table} LIMIT 1")
            require(missing.fetchone() is None, f"SQLite migration changed {table}")
    print(f"SQLite verified: schema {before} -> {after}", flush=True)


def walk_error(error):
    raise error


def validate_tree(path):
    info = path.lstat()
    require(info.st_uid == 0 and not path.is_mount(), f"Manual migration required for {path}")
    if stat.S_ISDIR(info.st_mode):
        for child in path.iterdir():
            validate_tree(child)
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"Unsafe data entry {path}")


def validate_layout(config, root, target):
    services = config["services"]
    project = config["name"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project), "Unexpected Compose project")
    expected = {"media-node", "watchtower"}
    if target == "full":
        expected.update(("control-init", "control-plane", "frontend"))
        if "garage" in services:
            expected.update(("garage", "garage-init"))
        if "caddy" in services:
            expected.add("caddy")
    require(set(services) == expected, "Unexpected Compose services")
    binds = {"media-node": ("/app/fluxomni-data", "data")}
    if target == "full":
        binds["control-plane"] = ("/app/fluxomni-data", "data")
    if "garage" in services:
        binds["garage"] = ("/var/lib/garage", "data/garage")
        for file in ("config.toml", "credentials.env"):
            require((root / "object-storage" / file).is_file(), "Missing Garage credentials")
    for service, (destination, source) in binds.items():
        mounts = services[service]["volumes"]
        matches = [v for v in mounts if v["target"] == destination]
        require(len(matches) == 1 and matches[0]["type"] == "bind"
                and matches[0]["source"] == str(root / source) and not matches[0].get("read_only"),
                f"Custom {service} storage requires manual migration")
        for volume in mounts:
            if volume["target"] == "/app/fluxomni-data/videos":
                require(volume.get("source") == str(root / "data/videos")
                        or (service == "media-node" and volume["type"] == "volume"
                            and volume["source"] == "media-node-cache"),
                        "Custom shared video storage requires manual migration")
    volumes = config.get("volumes", {})
    keys = set(SECRETS) if target == "full" else set()
    if "caddy" in services:
        keys.add("caddy_data")
    if target == "full" and "media-node-cache" in volumes:
        keys.add("media-node-cache")
    require(set(volumes) == keys, "Unexpected project volumes")
    for key, spec in volumes.items():
        require(spec["name"] == project + "_" + key and not spec.get("external")
                and not spec.get("driver_opts"), "Custom volumes require manual migration")
    return binds, volumes


def verify_owners(config, root, binds, volumes):
    project = config["name"]
    containers = compose("ps", "--all", "--quiet").split()
    require(containers, "Missing existing containers")
    owners = json.loads(output("docker", "inspect", *containers))
    present = set()
    for owner in owners:
        labels = owner["Config"]["Labels"]
        service = labels["com.docker.compose.service"]
        require(labels["com.docker.compose.project"] == project
                and labels["com.docker.compose.project.working_dir"] == str(root)
                and service in config["services"], "Foreign container in project")
        present.add(service)
        if service in binds:
            target, source = binds[service]
            require(any(m["Destination"] == target and m["Source"] == str(root / source)
                        and m["Type"] == "bind" and m["RW"] for m in owner["Mounts"]),
                    f"Actual {service} storage differs from configuration")
        for mount in config["services"][service].get("volumes", []):
            if mount["type"] == "volume":
                name = volumes[mount["source"]]["name"]
                require(any(m.get("Name") == name and m["Destination"] == mount["target"]
                            for m in owner["Mounts"]), "Actual credential volume changed")
    require(set(binds) <= present and ("caddy" not in config["services"] or "caddy" in present),
            "Missing storage owner")
    require(all(any(m.get("Name") == v["name"] for c in owners for m in c["Mounts"])
                for v in volumes.values()), "Missing volume owner")
    for key, spec in volumes.items():
        name = spec["name"]
        info, = json.loads(output("docker", "volume", "inspect", name))
        labels = info["Labels"] or {}
        require(info["Driver"] == "local" and not info.get("Options")
                and labels.get("com.docker.compose.project") == project
                and labels.get("com.docker.compose.volume") == key, "Foreign volume")
        users = output("docker", "ps", "-aq", "--no-trunc", "--filter", "volume=" + name)
        require(set(users.split()) <= {c["Id"] for c in owners}, "Shared Docker volume")


def preparation(root, node):
    key = hashlib.sha256(str(root).encode()).hexdigest()[:24]
    owner = Path("/var/lib/fluxomni-preparation") / key
    group = Path("/sys/fs/cgroup") / ("fluxomni-preparation-" + key)
    if not owner.exists():
        require(not node.get("environment", {}).get("FLUXOMNI_PREPARATION_CGROUP_ROOT"),
                "Missing preparation ownership record")
        return None
    marker = owner / "owner.json"
    expected = {"schema": 1, "installation": str(root), "root": str(group)}
    require(not owner.is_symlink() and not marker.is_symlink()
            and marker.stat().st_uid == 0 and json.loads(marker.read_text()) == expected,
            "Unexpected preparation owner")
    unit = Path("/etc/systemd/system") / f"fluxomni-preparation-{key}.service"
    helper = Path("/usr/local/libexec/fluxomni-preparation") / key
    for path in (unit, helper / "prepare.py"):
        require(path.is_file() and not path.is_symlink() and path.stat().st_uid == 0
                and not (path.stat().st_mode & 0o022), "Unsafe preparation boot files")
    return group, unit, helper, owner


def volume_command(name, writable=False):
    mount = f"type=volume,source={name},target=/volume,volume-nocopy"
    command = ["docker", "run", "--rm", "--network", "none", "--read-only",
               "--security-opt", "no-new-privileges:true", "--cap-drop", "ALL"]
    if writable:
        command += ["--cap-add", "CHOWN"]
    else:
        mount += ",readonly"
    return [*command, "--mount", mount, IMAGE]


def backup_volume(backup, key, name):
    archive = backup / (key + ".tar")
    with archive.open("xb") as stream:
        run(*volume_command(name), "tar", "-C", "/volume", "-cf", "-", ".", stdout=stream)
    with tarfile.open(archive) as tar:
        files = set()
        for member in tar:
            require(member.uid == 0 and (member.isfile() or member.isdir()),
                    f"Unexpected ownership or links in {key}")
            if member.isfile() and member.size:
                files.add(str(Path(member.name)))
        require(SECRETS.get(key, set()) <= files, f"Missing credentials in {key}")


def assign_volume(name, uid, gid):
    run(*volume_command(name, True), "python3", "-IB", "-c", """
import os, sys
uid, gid = map(int, sys.argv[1:])
def fail(error):
    raise error
for root, dirs, files in os.walk("/volume", topdown=False, onerror=fail):
    for file in files:
        os.chown(os.path.join(root, file), uid, gid, follow_symlinks=False)
    os.chmod(root, 0o700)
    os.chown(root, uid, gid)
""", str(uid), str(gid))


# @lat: [[installation#Cold server migration]]
def migrate(root, target, capacity, uid, gid):
    require(os.geteuid() == 0 and uid > 0 and gid > 0, "Invalid runtime account")
    require(not (root / ".install-mode").is_symlink(), "Invalid mode file")
    require(not os.path.lexists(root / ".migration-pending"), "Recover the pending migration first")
    require(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT")
            and output("docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}").startswith("unix://"),
            "Migration requires a local Docker Engine")
    if target == "full":
        require(re.search(r"^FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=\S+$",
                          (root / ".env").read_text(), re.MULTILINE),
                "Missing internal authentication token")
    else:
        credential = root / "node-secrets/credential"
        require(credential.is_file() and credential.stat().st_size, "Missing node credential")
    config = json.loads(compose("config", "--format", "json"))
    binds, volumes = validate_layout(config, root, target)
    verify_owners(config, root, binds, volumes)
    prep = preparation(root, config["services"]["media-node"])
    data = root / "data"
    validate_tree(data)
    if target == "full":
        require((data / "state.db").is_file(), "Missing SQLite database")
    if volumes:
        run("docker", "pull", IMAGE, stdout=subprocess.DEVNULL)
    backup = Path(tempfile.mkdtemp(prefix=".fluxomni-backup-", dir=root.parent))
    print(f"Migration backup: {backup}", flush=True)
    compose("stop", "--timeout", "60")
    require(not compose("ps", "--status", "running", "--quiet"), "Containers still running")
    if target == "full":
        run(sys.executable, capacity, "preflight", "--mode", "drained", "--docker", "docker",
            stdout=subprocess.DEVNULL)
    if prep:
        group, unit, helper, owner = prep
        require(not group.exists() or "populated 0" in (group / "cgroup.events").read_text(),
                "Preparation workers are still running")
    validate_tree(data)
    run("cp", "-a", "--reflink=auto", root, backup / "install")
    if target == "full":
        verify_database(root, backup)
    for key, spec in volumes.items():
        backup_volume(backup, key, spec["name"])
    if prep:
        for path, dest in ((unit, "boot.service"), (helper, "helper"), (owner, "owner")):
            run("cp", "-a", path, backup / dest)
    (backup / "complete").write_text(str(root) + "\n")
    os.sync()
    print("Cold backup complete. Keep it until the upgrade is verified.", flush=True)
    with (root / ".migration-pending").open("x") as pending:
        pending.write(str(backup) + "\n")
    if prep:
        run("systemctl", "disable", "--now", unit.name)
        for path in (unit, helper, owner):
            path.rename(path.with_name(path.name + ".legacy-" + backup.name))
        run("systemctl", "daemon-reload")
    for spec in volumes.values():
        assign_volume(spec["name"], uid, gid)
    for folder, dirs, files in os.walk(data, topdown=False, onerror=walk_error):
        for file in files:
            os.chown(Path(folder) / file, uid, gid, follow_symlinks=False)
        os.chown(folder, uid, gid)
    data.chmod(0o700)
    os.chown(root, 0, gid)
    root.chmod(0o710)
    (root / ".env").chmod(0o600)
    (root / ".install-mode").write_text("server\n")


if __name__ == "__main__":
    try:
        fd = os.open(".", os.O_DIRECTORY)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if sys.argv[1] == "verify":
            verify_database(Path.cwd(), Path(Path(".migration-pending").read_text().strip()))
        else:
            migrate(Path.cwd(), sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    except (sqlite3.Error, OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Migration stopped: {error}. Keep all data and the cold backup.")
