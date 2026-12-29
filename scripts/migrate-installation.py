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
import uuid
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


FILES_CHANGED = "SQLite migration changed files"
RECIPE = "thumbnail-jpeg-320x180-v1"
RELAY = {"location_type": "ControlPlaneRelay", "authority": "Durable"}


def document(raw):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), FILES_CHANGED)
        return obj

    value = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(value, dict), FILES_CHANGED)
    return value


def check_node_cache(db, key, artifact):
    # These two Core catalog entries refer to node-owned bytes. Validate their
    # identities only after comparing both file documents and normalization rows.
    location = artifact["location"]
    lookup = artifact["lookup"]
    lifecycle = artifact["lifecycle"]
    object_key = lookup["object_key"]
    require(lifecycle["policy"] == "CacheOnly" and location["object_key"] == object_key,
            FILES_CHANGED)
    if location["location_type"] == "ControlPlaneRelay" and artifact["kind"] == "Recording":
        prefix, node, store, output, name = object_key.split("/")
        require(prefix == "recordings" and node and not set(node).intersection("\\?#")
                and str(uuid.UUID(store)) == store and uuid.UUID(store).int
                and str(uuid.UUID(output)) == output == lookup["output_id"]
                and name not in ("", ".", "..") and "\\" not in name, FILES_CHANGED)
        # DVR inventory uses a length-prefixed output and origin-qualified path.
        digest = hashlib.sha256(b"fluxomni:dvr-recording-file-id:v1")
        for part in (output.encode(), object_key.encode()):
            digest.update(len(part).to_bytes(8, "big") + part)
        require(key == "recording_v1_" + digest.hexdigest(), FILES_CHANGED)
        return

    require(location["location_type"] == "NodeCache" and artifact["kind"] == "Render"
            and object_key == key and re.fullmatch("normalized-[0-9a-f]{64}", key),
            FILES_CHANGED)
    row = db.execute("SELECT output_file_id, source_file_id, recipe_version, toolchain "
                     "FROM original.normalization_outputs WHERE catalog_file_id=?", (key,)).fetchone()
    require(row and row[0] == key and row[1] == lookup["source_file_id"] == lifecycle["source_file_id"]
            and re.fullmatch(f"playlist-ts-v{row[2]}/[0-9a-f]{{64}}", lookup["recipe_id"])
            and hashlib.sha256(f"{lookup['recipe_id']}:{row[3]}".encode()).hexdigest()
            == lookup["recipe_hash"], FILES_CHANGED)


def local_relay(db, key, artifact):
    # Core treats legacy Local rows without an artifact as relay sources.
    # ArtifactCatalogEntry derives missing publish metadata from location.
    if artifact is None:
        return True
    location = artifact["location"]
    declared = {field: location[field] for field in RELAY}
    publish = artifact.get("publish")
    if publish is not None:
        require(all(publish[field] == value for field, value in declared.items()), FILES_CHANGED)
    if declared == RELAY:
        return True
    if declared["authority"] == "NonDurable":
        check_node_cache(db, key, artifact)
        return False
    require(declared == {"location_type": "ObjectStorage", "authority": "Durable"}
            and location["object_key"], FILES_CHANGED)
    return False


def source_descriptor(artifact):
    # Core refreshes delivery URLs when it captures a task. Neither URL is
    # included in the durable source version. Preserve every other field.
    result = artifact.copy()
    for field in ("location", "lookup"):
        result[field] = artifact[field].copy()
        result[field].pop("fetch_url", None)
    return result


def fingerprint(directory, name):
    require(isinstance(name, str) and Path(name).name == name and name not in ("", ".", ".."),
            FILES_CHANGED)
    videos = directory / "data/videos"
    parent = os.open(videos, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    finally:
        os.close(parent)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, FILES_CHANGED)
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        require(info.st_ctime_ns == os.fstat(fd).st_ctime_ns, FILES_CHANGED)
        return digest.hexdigest(), info


def receipt(db, schema, file_id):
    # Core keeps the operation and immutable execution input even after cleanup.
    rows = db.execute(f"""
        SELECT o.publication, o.operation_id, o.source_file_id, o.source_version,
               o.sha256, o.bytes, i.source_sha256, i.source_bytes, i.toolchain,
               i.version, i.recipe, i.file
        FROM {schema}.thumbnail_operations o LEFT JOIN {schema}.thumbnail_operation_inputs i
          ON i.operation_id=o.operation_id AND i.codec=1
        WHERE o.result_file_id=? LIMIT 2
    """, (file_id,)).fetchall()
    require(len(rows) == 1 and rows[0][-1] is not None, FILES_CHANGED)
    return rows[0]


def verify_job(db, schema, op, result, digest, expected):
    source = expected["source"]["file_id"]
    jobs = db.execute(f"""
        SELECT j.job_id, j.desired_signature, i.input, j.output FROM {schema}.artifact_jobs j
        JOIN {schema}.artifact_job_inputs i ON i.job_id=j.job_id
        WHERE j.kind='Thumbnail' AND i.kind='Thumbnail' AND j.state='Succeeded'
          AND i.codec=1 AND i.operation_id IS NULL
          AND i.thumbnail_operation_id=? AND j.desired_key=? LIMIT 2
    """, (op, "thumbnail:" + op)).fetchall()
    require(len(jobs) == 1, FILES_CHANGED)
    job, signature, job_input, output = jobs[0]
    indexed = db.execute(f"SELECT position, file_id FROM {schema}.artifact_job_files "
                         "WHERE job_id=? AND role='source'", (job,)).fetchall()
    require(indexed == [(0, source)] and document(job_input) == expected and
            re.fullmatch(result + r":[0-9]{1,20}", signature) and
            int(signature.split(":")[1]) < 2**64 and
            document(output) == {"key": result, "sha256": digest}, FILES_CHANGED)


def verify_thumbnail(db, schema, directory, file_id, payload, sources, checked):
    require(re.fullmatch(r"thumbnail-[0-9a-f]{64}", file_id) and
            payload["artifact"]["kind"] == "Thumbnail", FILES_CHANGED)
    row = receipt(db, schema, file_id)
    state, op, source, revision, digest, size, sha, count, tool, version, recipe, captured = row
    require(state == "Ready" and source in sources and recipe == RECIPE, FILES_CHANGED)
    if schema == "original":
        require(receipt(db, "main", file_id) == ("Deleted", *row[1:]), FILES_CHANGED)

    # Mirror Core's admission operation ID and ThumbnailTask::key, not just a prefix.
    identity = json.dumps([source, revision, tool, recipe], ensure_ascii=False, separators=(",", ":"))
    require(hashlib.sha256(identity.encode()).hexdigest() == op and
            hashlib.sha256(revision.encode()).hexdigest() == version and
            re.fullmatch("[0-9a-f]{64}", tool), FILES_CHANGED)
    key = hashlib.sha256()
    for part in (recipe, source, sha, tool, version, str(count)):
        data = part.encode()
        key.update(len(data).to_bytes(8, "big") + data)
    result = key.hexdigest()
    require(file_id == "thumbnail-" + result, FILES_CHANGED)

    task = document(captured)
    expected = {"source": {"file_id": source, "sha256": sha, "bytes": count},
                "file": task, "toolchain": tool, "version": version, "recipe": recipe}
    verify_job(db, schema, op, result, digest, expected)
    if schema == "original":
        verify_job(db, "main", op, result, digest, expected)

    # Only local uploaded sources can change version here. chown changes ctime,
    # but leaves the descriptor, inode, size, mtime and contents intact.
    original, checksum, info = sources[source]
    artifact = source_descriptor(original)
    url = task["artifact"]["lookup"]["fetch_url"]
    require(task["file_id"] == source and task["state"] == "Local" and
            isinstance(url, str) and url.strip() and
            source_descriptor(task["artifact"]) == artifact and
            sha == checksum and count == info.st_size, FILES_CHANGED)
    descriptor, dev, ino, length, sec, ns, csec, cns = revision.rsplit(":", 7)
    ctime = int(csec) * 10**9 + int(cns)
    require(document(descriptor) == artifact and
            (int(dev), int(ino), int(length)) == (info.st_dev, info.st_ino, count) and
            int(sec) * 10**9 + int(ns) == info.st_mtime_ns and
            (ctime < info.st_ctime_ns if schema == "original" else ctime == info.st_ctime_ns),
            FILES_CHANGED)

    # The published catalog shape is closed. Extra ownership, lifecycle or
    # source fields must never turn a user asset into an expendable thumbnail.
    metadata = payload["local_metadata"]
    require(set(metadata) == {"size", "created_at"} and
            payload == {
                "file_id": file_id, "name": "Video thumbnail", "state": "Local",
                "error": None, "stream_stat": None, "local_metadata": metadata,
                "artifact": {
                    "kind": "Thumbnail", "publish": RELAY,
                    "location": dict(RELAY, object_key=file_id),
                    "lookup": {"object_key": file_id, "source_file_id": source,
                               "recipe_id": recipe + ":" + result, "recipe_hash": result},
                    "lifecycle": {"policy": "FollowSource", "source_file_id": source},
                },
            }, FILES_CHANGED)
    actual, stored = fingerprint(directory, file_id)
    checked[directory / "data/videos" / file_id] = stored
    require(actual == digest and 0 < stored.st_size <= 262144 and
            size == f"{stored.st_size:020}" and metadata["size"] == stored.st_size, FILES_CHANGED)


def verify_files(db, root, cold):
    def catalog(schema):
        rows = db.execute(f"SELECT file_id, file_order_key, payload, deletion_pending "
                          f"FROM {schema}.files ORDER BY file_order_key")
        result = {}
        for position, (key, order, raw, pending) in enumerate(rows):
            require(key not in result and order == f"{position:020}", FILES_CHANGED)
            result[key] = raw, pending
        return result

    for table in ("file_tags", "normalization_outputs"):
        for left, right in (("original", "main"), ("main", "original")):
            changed = db.execute(f"SELECT * FROM {left}.{table} "
                                 f"EXCEPT SELECT * FROM {right}.{table} LIMIT 1")
            require(changed.fetchone() is None, FILES_CHANGED)
    before, after = catalog("original"), catalog("main")
    # Removing a generated row can renumber later positions. Keep relative order.
    require([k for k in before if k in after] == [k for k in after if k in before], FILES_CHANGED)
    sources = {}
    checked = {}
    for key, row in before.items():
        if key not in after:
            continue
        require(row == after[key], FILES_CHANGED)
        file = document(row[0])
        require(file["file_id"] == key, FILES_CHANGED)
        artifact = file.get("artifact")
        if file.get("state") == "Local" and local_relay(db, key, artifact):
            old, saved = fingerprint(cold, key)
            current, info = fingerprint(root, key)
            require(old == current, FILES_CHANGED)
            checked[cold / "data/videos" / key] = saved
            checked[root / "data/videos" / key] = info
            if (artifact and artifact["kind"] == "SourceAsset" and
                    artifact.get("publish") == RELAY and row[1] is None):
                sources[key] = artifact, current, info

    for schema, directory, rows, other in (("original", cold, before, after),
                                           ("main", root, after, before)):
        for key in rows.keys() - other.keys():
            raw, pending = rows[key]
            require(pending is None, FILES_CHANGED)
            verify_thumbnail(db, schema, directory, key, document(raw), sources, checked)

    # Writers must already be stopped. Detect unexpected changes to an earlier
    # path while hashing a later file, including unlink, replacement or rewrite.
    for path, saved in checked.items():
        now = path.lstat()
        require(os.path.samestat(now, saved) and now.st_ctime_ns == saved.st_ctime_ns,
                FILES_CHANGED)


def verify_database(root, backup):
    # The control plane owns schema changes. Compare the cold copy in one read transaction.
    def uri(directory):
        path = directory / "data/state.db"
        require(not path.is_symlink() and path.is_file(), "Missing SQLite database")
        return path.as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri(root), uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("ATTACH ? AS original", (uri(backup / "install"),))
        versions = [db.execute(f"PRAGMA {name}.data_version").fetchone()
                    for name in ("main", "original")]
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
        ):
            missing = db.execute(f"SELECT {columns} FROM original.{table} "
                                 f"EXCEPT SELECT {columns} FROM main.{table} LIMIT 1")
            require(missing.fetchone() is None, f"SQLite migration changed {table}")
        if (before, after) == (37, 38):
            try:
                verify_files(db, root, backup / "install")
            except (AttributeError, KeyError, OSError, TypeError, ValueError, RecursionError) as error:
                raise RuntimeError(FILES_CHANGED) from error
        else:
            require(db.execute("SELECT file_id FROM original.files EXCEPT SELECT file_id "
                               "FROM main.files LIMIT 1").fetchone() is None, FILES_CHANGED)
        db.execute("COMMIT")
        for name, version in zip(("main", "original"), versions):
            require(db.execute(f"PRAGMA {name}.data_version").fetchone() == version,
                    "SQLite changed during verification")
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
