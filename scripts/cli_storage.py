"""Storage configuration and verified object migration."""
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from cli_install import (
    HETZNER_REGIONS,
    CtlError,
    install_target,
    read_env_value,
    storage_kind,
)


def storage_root(args, environ, cwd):
    if args.target == "media-node":
        raise CtlError("external storage needs a control plane")
    here = Path(cwd or os.getcwd()).resolve()
    selected = args.dir if args.dir is not None else environ.get("FLUXOMNI_DIR")
    if selected is not None and not selected.strip():
        raise CtlError("empty installation directory")
    root = (here / Path(selected).expanduser()).resolve() if selected else here
    target = install_target(root)
    if target == "media-node":
        raise CtlError("external storage needs a control plane")
    if not target and (args.dir is None or getattr(args, "action", "configure") != "configure"):
        raise CtlError(f"{root} is not a full Fluxomni install. Use --dir for a new one")
    for path in (root / "object-storage", root / ".env", root / "docker-compose.yml"):
        if path.is_symlink():
            raise CtlError("refusing a linked installation or storage configuration")
    return root


def private_write(path, data):
    if path.is_symlink():
        raise CtlError("refusing a linked storage configuration")
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as handle:
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(handle.name, path)
        finally:
            Path(handle.name).unlink(missing_ok=True)


def configure_s3(args, root, environ):
    import getpass

    if getattr(args, "provider", None) == "hetzner":
        if args.region not in HETZNER_REGIONS or args.endpoint:
            raise CtlError("for Hetzner choose --region hel1, fsn1 or nbg1 and omit --endpoint")
        args.endpoint = f"https://{args.region}.your-objectstorage.com"
    if not re.fullmatch(r"https://[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]{1,5})?", args.endpoint or ""):
        raise CtlError("use an HTTPS S3 endpoint without a path or credentials, e.g. https://hel1.your-objectstorage.com")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", args.bucket):
        raise CtlError("invalid bucket")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.region):
        raise CtlError("invalid region")
    directory = root / "object-storage"
    garage = (directory / "config.toml").exists() or storage_kind(root) == "Garage"
    if garage and args.command == "configure-s3":
        raise CtlError("Garage configured. Run fluxomnictl storage status, then storage configure and storage migrate")
    output = directory / ("destination.env" if garage else "external.env")
    if output.is_symlink() or (directory / "config.toml").is_symlink():
        raise CtlError("refusing a linked storage configuration")
    backend = (
        "id=control_plane_relay,label=Local staging,path=/app/fluxomni-data/videos;"
        f"id=object_storage,label=S3 storage,location_type=OBJECT_STORAGE,kind=s3,bucket={args.bucket},"
        f"region={args.region},endpoint_url={args.endpoint},path_style=true,fetch_mode=presigned,presign_ttl_seconds=300"
    )
    if not garage and output.exists() and output.read_text().splitlines()[:1] != ["FLUXOMNI_STORAGE_BACKEND=" + backend]:
        raise CtlError("migrate existing objects before changing destination")
    print(f"Installation: {root}\nDestination: {args.endpoint} / {args.bucket}")
    values = {"FLUXOMNI_STORAGE_BACKEND": backend, "AWS_EC2_METADATA_DISABLED": "true"}
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        value = environ.get(key)
        if not value and sys.stdin.isatty():
            value = getpass.getpass(key + " ")
        if not value or not re.fullmatch(r"[a-zA-Z0-9_+/=.-]+", value):
            raise CtlError(f"missing or invalid {key}")
        values[key] = value
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_write(output, "".join(f"{key}={value}\n" for key, value in values.items()).encode())
    if garage:
        print("Destination staged. Garage is unchanged. Run fluxomnictl storage test, then storage migrate.")
    else:
        print("External S3 configuration saved. Run the full installer to apply it.")


def s3_settings(root, source=False):
    if source:
        def saved(key, default=""):
            return read_env_value(root / ".env", "FLUXOMNI_OBJECT_STORAGE_" + key) or default
        port = saved("API_PORT", "3900")
        if not port.isdecimal():
            raise CtlError("invalid Garage API port")
        return (f"http://127.0.0.1:{port}", "us-east-1", saved("BUCKET"), saved("ACCESS_KEY"), saved("SECRET_KEY"))
    path = root / "object-storage" / ("destination.env" if storage_kind(root) == "Garage" else "external.env")
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise CtlError("use storage configure first and keep the destination file private")
    values = dict(line.split("=", 1) for line in path.read_text().splitlines())
    backend = dict(part.split("=", 1) for part in values["FLUXOMNI_STORAGE_BACKEND"].split(";")[-1].split(","))
    if not re.fullmatch(r"https://[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]{1,5})?", backend["endpoint_url"]):
        raise CtlError("external S3 requires HTTPS")
    return (backend["endpoint_url"], backend["region"], backend["bucket"],
            values["AWS_ACCESS_KEY_ID"], values["AWS_SECRET_ACCESS_KEY"])


def s3_client(settings):
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        raise CtlError("install boto3 for the CLI Python, e.g. apt install python3-boto3") from None
    endpoint, region, _bucket, key, secret = settings
    if not all(settings):
        raise CtlError("incomplete S3 configuration")
    client = boto3.client("s3", endpoint_url=endpoint, region_name=region,
                          aws_access_key_id=key, aws_secret_access_key=secret,
                          config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                                        connect_timeout=10, read_timeout=120))
    # Older distro SDKs do not expose IfNoneMatch as a keyword argument.
    def exclusive(request, operation_name, **kwargs):
        if operation_name != "UploadPart":
            request.headers["If-None-Match"] = "*"
        # Stream without waiting for an interim 100 response from a proxy.
        if "Expect" in request.headers:
            del request.headers["Expect"]
    for operation in ("PutObject", "CompleteMultipartUpload", "UploadPart"):
        client.meta.events.register("before-sign.s3." + operation, exclusive)
    return client


def inventory(client, bucket):
    objects = {}
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket)
    for page in pages:
        for entry in page.get("Contents", []):
            key = entry["Key"]
            if key in objects:
                raise CtlError("object inventory changed during listing")
            objects[key] = (entry["Size"], entry["ETag"])
    return objects


def storage_test(client, bucket):
    client.list_objects_v2(Bucket=bucket, MaxKeys=1)
    probe = {"Bucket": bucket, "Key": "fluxomni-test-" + secrets.token_hex(20)}
    data = secrets.token_bytes(128)
    client.put_object(**probe, Body=data)
    try:
        with closing(client.get_object(**probe)["Body"]) as body:
            if body.read() != data:
                raise CtlError("S3 probe content mismatch")
    finally:
        client.delete_object(**probe)
    print("S3 list, write, read and probe deletion passed.")


def read_digest(client, bucket, key, etag, meta):
    digest = hashlib.sha256()
    reply = client.get_object(Bucket=bucket, Key=key, IfMatch=etag)
    with closing(reply["Body"]) as body:
        # S3 user metadata names travel as case-insensitive HTTP headers.
        if ({k.lower(): v for k, v in reply.get("Metadata", {}).items()}
                != {k.lower(): v for k, v in meta.get("Metadata", {}).items()}
                or any(reply.get(k) != v for k, v in meta.items() if k != "Metadata")):
            raise CtlError("destination object metadata mismatch")
        for block in iter(lambda: body.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_object(source, target, old, new, key, size, etag):
    obj = source.get_object(Bucket=old, Key=key, IfMatch=etag)
    address = {"Bucket": new, "Key": key}
    meta = {k: obj[k] for k in ("ContentType", "ContentDisposition", "ContentEncoding",
                                "ContentLanguage", "CacheControl", "Expires", "Metadata") if k in obj}
    digest = hashlib.sha256()
    with closing(obj["Body"]) as body:
        if obj["ContentLength"] != size:
            raise CtlError("source size changed")
        if size <= 16 * 1024**2:
            data = body.read()
            if len(data) != size:
                raise CtlError("incomplete object read")
            digest.update(data)
            target.put_object(**address, **meta, Body=data)
        else:
            upload = target.create_multipart_upload(**address, **meta)
            parts = []
            remaining = size
            try:
                part_size = max(16 * 1024**2, (size + 9999) // 10000)
                while remaining:
                    data = body.read(min(remaining, part_size))
                    if not data:
                        raise CtlError("incomplete multipart source")
                    digest.update(data)
                    number = len(parts) + 1
                    reply = target.upload_part(**address, UploadId=upload["UploadId"], PartNumber=number, Body=data)
                    parts.append({"PartNumber": number, "ETag": reply["ETag"]})
                    remaining -= len(data)
                target.complete_multipart_upload(**address, UploadId=upload["UploadId"], MultipartUpload={"Parts": parts})
            except BaseException:
                target.abort_multipart_upload(**address, UploadId=upload["UploadId"])
                raise
    written = target.head_object(Bucket=new, Key=key)["ETag"]
    if read_digest(target, new, key, written, meta) != digest.hexdigest():
        raise CtlError("destination SHA-256 mismatch")
    return digest.hexdigest(), written


def library_keys(root, drained=False):
    path = root / "data/state.db"
    if path.is_symlink() or path.parent.is_symlink():
        raise CtlError("expected an installer-managed SQLite path")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if drained:
            if db.execute("SELECT singleton, capacity_initialized FROM execution_control").fetchall() != [(1, 1)] or db.execute(
                    "SELECT 1 FROM capacity_claims LIMIT 1").fetchone():
                raise CtlError("drain all reservations before migrating")
            for row in db.execute("SELECT payload FROM restreams"):
                if json.loads(row[0]).get("enabled") is not False:
                    raise CtlError("disable routes before migrating")
            if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise CtlError("SQLite integrity check failed")
            for table in ("recording_preservations", "slideshow_revisions"):
                exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
                ).fetchone()
                if exists and db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                    raise CtlError("recording preservation or slideshow history requires a separate storage migration")
        rows = db.execute("""SELECT json_extract(payload,'$.artifact.lookup.object_key') FROM files
                             WHERE json_extract(payload,'$.artifact.location.location_type')='ObjectStorage'
                             OR json_extract(payload,'$.artifact.lookup.object_key') GLOB 'sources/*'""")
        return {key for key, in rows}


def compose(root, *args):
    result = subprocess.run(["docker", "compose", "--profile", "auto-update", *args],
                            check=False, cwd=root, capture_output=True, text=True, timeout=300)
    if result.returncode:
        raise CtlError(f"docker compose {args[0]} failed. Check project state before continuing")
    return result.stdout.strip()


def active_garage(root, source):
    if os.environ.get("COMPOSE_PROFILES") or read_env_value(root / ".env", "COMPOSE_PROFILES"):
        raise CtlError("unset COMPOSE_PROFILES before migrating storage")
    if any(os.environ.get(key) for key in ("DOCKER_CONTEXT", "DOCKER_HOST", "COMPOSE_FILE", "COMPOSE_PROJECT_NAME")):
        raise CtlError("use the local Docker project without host or Compose overrides")
    if not subprocess.check_output(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                                   text=True).startswith("unix://"):
        raise CtlError("use the local Docker Engine")
    services = json.loads(compose(root, "config", "--format", "json"))["services"]
    expected = {"media-node", "frontend", "control-init", "control-plane", "garage", "garage-init", "watchtower"}
    if not expected <= services.keys() or services.keys() - expected - {"caddy"}:
        raise CtlError("manual migration required for custom Compose services")
    control = services["control-plane"]
    env = control["environment"]
    backend = env["FLUXOMNI_STORAGE_BACKEND"].split(";")[-1]
    fields = dict(part.split("=", 1) for part in backend.split(","))
    if (fields.get("bucket") != source[2] or fields.get("endpoint_url") != "http://garage:3900"
            or fields.get("prefix") or fields.get("id") != "object_storage"
            or env.get("AWS_ACCESS_KEY_ID") != source[3] or env.get("AWS_SECRET_ACCESS_KEY") != source[4]):
        raise CtlError("Garage configuration differs from saved settings")
    ids = compose(root, "ps", "-aq").split()
    if not ids:
        raise CtlError("expected existing control-plane and Garage containers")
    found = []
    for item in json.loads(subprocess.check_output(["docker", "inspect", *ids], cwd=root)):
        labels = item["Config"]["Labels"]
        if labels["com.docker.compose.project.working_dir"] != str(root):
            raise CtlError("foreign Compose project")
        service = labels["com.docker.compose.service"]
        if service not in services or (service == "watchtower" and item["State"]["Running"]):
            raise CtlError("stop automatic updates and check unexpected services before migration")
        if service not in ("garage", "control-plane"):
            continue
        found.append(service)
        if service == "garage":
            ports = item["NetworkSettings"]["Ports"]["3900/tcp"]
            if ports != [{"HostIp": "127.0.0.1", "HostPort": source[0].split(":")[-1]}]:
                raise CtlError("unexpected Garage API binding")
        elif not (any(m["Source"] == str(root / "data") and m["Destination"] == "/app/fluxomni-data"
                      for m in item["Mounts"]) and "FLUXOMNI_STORAGE_BACKEND=" + env["FLUXOMNI_STORAGE_BACKEND"] in item["Config"]["Env"]):
            raise CtlError("control-plane storage changed. Restore the original project first")
    if sorted(found) != ["control-plane", "garage"]:
        raise CtlError("expected one control plane and one Garage container")
    return sorted(services.keys() - {"garage"})


def cold_backup(root):
    backup = Path(tempfile.mkdtemp(prefix=".storage-backup-", dir=root))
    print(f"Keep this private backup: {backup}", flush=True)
    for name in (".env", "docker-compose.yml", "docker-compose.object-storage.yml",
                 "object-storage/config.toml", "object-storage/credentials.env"):
        original = root / name
        if original.is_symlink() or not original.is_file():
            raise CtlError("expected regular Garage configuration files")
        (backup / name).parent.mkdir(exist_ok=True, mode=0o700)
        shutil.copy2(original, backup / name)
    with closing(sqlite3.connect((root / "data/state.db").as_uri() + "?mode=ro", uri=True)) as db, closing(
        sqlite3.connect(backup / "state.db")
    ) as copy:
        db.backup(copy)
        if copy.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise CtlError("SQLite backup failed integrity check")
    return backup


def switch_storage(root, backup, destination):
    storage = root / "object-storage"
    overlay = root / "compose.external-s3.yml"
    external = storage / "external.env"
    project = root / "docker-compose.yml"
    old = "      - docker-compose.object-storage.yml\n"
    if project.read_text().count(old) != 1 or os.path.lexists(overlay) or os.path.lexists(external):
        raise CtlError("unexpected storage overlays. No changes applied")
    updated = project.read_text().replace(old, "      - compose.external-s3.yml\n")
    env = re.sub(r"^FLUXOMNI_(OBJECT_STORAGE_ENABLED|EXTERNAL_S3|OBJECT_STORAGE_ACCESS_KEY|OBJECT_STORAGE_SECRET_KEY)=.*\n?",
                 "", (root / ".env").read_text(), flags=re.MULTILINE)
    env += "\nFLUXOMNI_OBJECT_STORAGE_ENABLED=0\nFLUXOMNI_EXTERNAL_S3=1\n"
    marker = root / ".storage-migration-pending"
    with marker.open("x") as handle:
        handle.write(str(backup) + "\n")
    os.sync()
    try:
        compose(root, "stop", "garage")
        compose(root, "rm", "-f", "garage-init", "garage")
        private_write(external, destination)
        private_write(overlay, b"""services:
  control-plane:
    env_file:
      - ./object-storage/external.env
    environment:
      AWS_REQUEST_CHECKSUM_CALCULATION: WHEN_REQUIRED
""")
        private_write(root / ".env", env.encode())
        private_write(project, updated.encode())
        rendered = json.loads(compose(root, "config", "--format", "json"))["services"]
        settings = dict(line.split("=", 1) for line in destination.decode().splitlines())
        if "garage" in rendered or not settings.items() <= rendered["control-plane"]["environment"].items():
            raise CtlError("external storage failed Compose validation")
        for name, service in rendered.items():
            if name != "control-plane" and service.get("environment", {}).get("AWS_SECRET_ACCESS_KEY"):
                raise CtlError("unexpected credential exposure")
        for name in ("config.toml", "credentials.env"):
            (storage / name).rename(backup / ("original-" + name))
        (storage / "destination.env").rename(backup / "destination.env")
    except BaseException:
        for name in (".env", "docker-compose.yml"):
            private_write(root / name, (backup / name).read_bytes())
        for name in ("config.toml", "credentials.env", "destination.env"):
            saved = backup / ("destination.env" if name == "destination.env" else "original-" + name)
            if saved.exists():
                saved.rename(storage / name)
        overlay.unlink(missing_ok=True)
        external.unlink(missing_ok=True)
        marker.unlink()
        raise
    print("S3 selected. Keep clients disconnected until startup and application reads are verified.", flush=True)
    # Start the default services only. Never enable the automatic updater here.
    result = subprocess.run(["docker", "compose", "up", "-d", "--wait", "--wait-timeout", "180"],
                            env={**os.environ, "COMPOSE_PROFILES": ""},
                            check=False, cwd=root, capture_output=True, timeout=300)
    if result.returncode:
        raise CtlError("S3 selected but startup failed. Keep the backup and both buckets. Inspect docker compose ps")
    marker.unlink()


# @lat: [[installation#Verified Garage migration]]
def migrate_storage(root, args, interactive, ask):
    if storage_kind(root) != "Garage" or not (root / "object-storage/config.toml").is_file():
        raise CtlError("migration requires an active installer-managed Garage")
    src = s3_settings(root, True)
    staged = root / "object-storage/destination.env"
    dest = s3_settings(root)
    destination = staged.read_bytes()
    if s3_settings(root) != dest:
        raise CtlError("destination changed during setup")
    stop = active_garage(root, src)
    library_keys(root, drained=True)
    source, target = s3_client(src), s3_client(dest)
    old, new = src[2], dest[2]
    print(f"Stop applications at {root}, copy Garage {old} to {dest[0]}/{new}, verify and switch. Keep Garage data.")
    if not args.yes and (not interactive or ask("Clients disconnected, external writes stopped and backup taken? [y/N] ").strip().lower() not in ("y", "yes")):
        raise CtlError("migration not confirmed")
    if inventory(target, new):
        raise CtlError("destination must be empty")
    storage_test(target, new)
    compose(root, "stop", "--timeout", "60", *stop)
    print("Applications stopped. On failure check storage status before restarting.", flush=True)
    if set(compose(root, "ps", "--status", "running", "--services").split()) != {"garage"}:
        raise CtlError("only Garage may be running")
    keys = library_keys(root, drained=True)
    for client, bucket in ((source, old), (target, new)):
        if client.list_multipart_uploads(Bucket=bucket, MaxUploads=1).get("Uploads"):
            raise CtlError("unfinished multipart upload. Keep Garage until all uploads are settled")
    backup = cold_backup(root)
    objects = inventory(source, old)
    if not keys <= objects.keys():
        raise CtlError("Garage is missing referenced library objects")
    if inventory(target, new):
        raise CtlError("destination is no longer empty")
    verified = {}
    with (backup / "sha256.jsonl").open("x") as manifest:
        for key, (size, etag) in objects.items():
            digest, written = copy_object(source, target, old, new, key, size, etag)
            verified[key] = (size, written)
            print(json.dumps({"key": key, "bytes": size, "sha256": digest}), file=manifest, flush=True)
    if any(client.list_multipart_uploads(Bucket=bucket, MaxUploads=1).get("Uploads")
           for client, bucket in ((source, old), (target, new))):
        raise CtlError("multipart upload started during copy")
    if (inventory(source, old) != objects or inventory(target, new) != verified
            or any((root / name).read_bytes() != (backup / name).read_bytes()
                   for name in (".env", "docker-compose.yml", "docker-compose.object-storage.yml",
                                "object-storage/config.toml", "object-storage/credentials.env"))
            or keys != library_keys(root, drained=True) or (root / "object-storage/destination.env").read_bytes() != destination
            or set(compose(root, "ps", "--status", "running", "--services").split()) != {"garage"}):
        raise CtlError("state changed during copy. Garage remains selected")
    print(f"SHA-256 verified {len(objects)} objects, {sum(v[0] for v in objects.values())} bytes.", flush=True)
    switch_storage(root, backup, destination)
    print("External S3 started. Garage files and the cold backup are retained.")


def storage_command(args, root, environ, interactive, ask):
    if args.action == "status":
        kind = storage_kind(root)
        print(f"Installation: {root}\nConfigured backend: {kind}")
        if (root / ".storage-migration-pending").exists():
            print("Migration incomplete. Check .storage-migration-pending and verify both stores.")
        if (root / "object-storage/destination.env").is_file():
            print("Pending destination:", *s3_settings(root)[:3])
        if kind != "Local":
            settings = s3_settings(root, kind == "Garage")
            print("Endpoint, region, bucket:", *settings[:3])
            print("Library object keys:", len(library_keys(root)))
            objects = inventory(s3_client(settings), settings[2])
            print(f"Objects: {len(objects)}  Bytes: {sum(v[0] for v in objects.values())}")
        return
    if (root / ".storage-migration-pending").exists():
        raise CtlError("recover the interrupted migration before changing storage")
    if args.action == "configure":
        configure_s3(args, root, environ)
    elif args.action == "test":
        settings = s3_settings(root)
        storage_test(s3_client(settings), settings[2])
    else:
        migrate_storage(root, args, interactive, ask)
