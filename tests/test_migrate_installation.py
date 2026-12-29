import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
from contextlib import closing
import sqlite3
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/migrate-installation.py"
migration = runpy.run_path(str(SCRIPT))


@pytest.fixture
def database(tmp_path):
    backup = tmp_path / "backup"
    for folder in (backup / "install", tmp_path):
        (folder / "data").mkdir(parents=True)
        db = sqlite3.connect(folder / "data/state.db")
        db.executescript("""
            PRAGMA user_version=37;
            CREATE TABLE schema_migrations(version INTEGER, checksum);
            INSERT INTO schema_migrations VALUES(37, 'old');
            CREATE TABLE users(user_id PRIMARY KEY, username, payload);
            INSERT INTO users VALUES(1, 'admin', '{"password":"hash"}');
            CREATE TABLE node_credentials(node_id, credential_id, token_hash);
            INSERT INTO node_credentials VALUES(1, 2, 'token');
            CREATE TABLE media_nodes(media_node_id);
            CREATE TABLE restreams(restream_id, owner_id REFERENCES users(user_id));
            INSERT INTO restreams VALUES(2, 1);
            CREATE TABLE settings(settings_id, settings_key);
            CREATE TABLE file_tags(file_id, tag, created_at);
            CREATE TABLE normalization_outputs(catalog_file_id);
            CREATE TABLE files(file_id TEXT PRIMARY KEY, file_order_key, payload, deletion_pending);
            INSERT INTO files VALUES('3', '00000000000000000000', '{"file_id":"3"}', NULL);
        """)
        db.close()
    db = sqlite3.connect(tmp_path / "data/state.db")
    db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA user_version=38;
        INSERT INTO schema_migrations VALUES(38, 'new');
        UPDATE users SET payload=json_set(payload, '$.last_login_at', 1);
    """)
    yield db, tmp_path, backup
    db.close()


# @lat: [[installation#SQLite migration checks]]
@pytest.mark.parametrize("damage", [
    "DELETE FROM files",
    "DELETE FROM node_credentials",
    "UPDATE users SET payload='{}'",
    "UPDATE schema_migrations SET checksum='changed' WHERE version=37",
    "INSERT INTO restreams VALUES(3, 99)",
    "PRAGMA user_version=39",
])
def test_database_migration(database, damage):
    db, root, backup = database
    migration["verify_database"](root, backup)
    db.executescript(damage)
    with pytest.raises(RuntimeError):
        migration["verify_database"](root, backup)


def test_refuse_external_storage(tmp_path):
    services = {name: {} for name in ("media-node", "watchtower")}
    services["media-node"]["volumes"] = [
        {"target": "/app/fluxomni-data", "type": "bind", "source": "/other"}
    ]
    with pytest.raises(RuntimeError, match="Custom"):
        migration["validate_layout"]({"name": "node", "services": services}, tmp_path, "media-node")


def publish(db, videos, source, artifact, position):
    # Independent fixture for the schema 37/38 relay source and v1 thumbnail recipe.
    def sha(data):
        return hashlib.sha256(data).hexdigest()

    def compact(data):
        return json.dumps(data, separators=(",", ":"))

    path = videos / source
    info = path.stat()
    size = info.st_size
    revision = ":".join(map(str, [compact(artifact), info.st_dev, info.st_ino, size,
                                 *divmod(info.st_mtime_ns, 10**9), *divmod(info.st_ctime_ns, 10**9)]))
    tool, recipe = "b" * 64, "thumbnail-jpeg-320x180-v1"
    version, checksum = sha(revision.encode()), sha(path.read_bytes())
    op = sha(compact([source, revision, tool, recipe]).encode())
    parts = (recipe, source, checksum, tool, version, str(size))
    key = sha(b"".join(len(p).to_bytes(8, "big") + p.encode() for p in parts))
    name = "thumbnail-" + key
    image = bytes.fromhex("ffd8ffd9")  # Opaque fixture bytes, no media decoding in the installer.
    (videos / name).write_bytes(image)
    relay = artifact["publish"]
    payload = {
        "file_id": name, "name": "Video thumbnail", "state": "Local", "error": None,
        "stream_stat": None, "local_metadata": {"size": len(image), "created_at": None},
        "artifact": {
            "kind": "Thumbnail", "publish": relay, "location": dict(relay, object_key=name),
            "lookup": {"object_key": name, "source_file_id": source,
                       "recipe_id": recipe + ":" + key, "recipe_hash": key},
            "lifecycle": {"policy": "FollowSource", "source_file_id": source},
        },
    }
    db.execute("INSERT INTO files VALUES(?,?,?,NULL)", (name, f"{position:020}", compact(payload)))
    db.execute("""INSERT INTO thumbnail_operations
        (operation_id,source_file_id,source_version,result_file_id,publication,sha256,bytes,
         created_seconds,created_nanos,retry_generation,used_attempts,requires_retry)
        VALUES(?,?,?,?,'Ready',?,?,1,0,?,0,0)""",
        (op, source, revision, name, sha(image), f"{len(image):020}", "0"*20))
    captured = compact({"file_id": source, "state": "Local", "artifact": artifact})
    db.execute("INSERT INTO thumbnail_operation_inputs VALUES(?,1,?,?,?,?,?,?)",
               (op, checksum, size, tool, version, recipe, captured))
    db.execute("""INSERT INTO artifact_jobs
        (job_id,snapshot_position,kind,desired_key,desired_signature,requester,retry_budget,
         attempt_count,state,output,permanent_failure)
        VALUES(?,?,'Thumbnail',?,?,'Planner',3,1,'Succeeded',?,0)""",
        (op, db.execute("SELECT count(*) FROM artifact_jobs").fetchone()[0],
         "thumbnail:" + op, key + ":0", compact({"key": key, "sha256": sha(image)})))
    db.execute("INSERT INTO artifact_job_inputs VALUES(?,'Thumbnail',1,NULL,?,?)", (op, captured, op))
    return name


def rotate(root, db):
    videos = root / "data/videos"
    videos.mkdir()
    relay = {"location_type": "ControlPlaneRelay", "authority": "Durable"}
    source = "upload"
    key = "source-assets/" + source
    artifact = {"kind": "SourceAsset", "location": dict(relay, object_key=key),
                "publish": relay, "lookup": {"object_key": key},
                "lifecycle": {"policy": "FollowSource"}}
    media = videos / source
    media.write_bytes(b"original video")
    payload = json.dumps({"file_id": source, "state": "Local", "artifact": artifact})
    db.execute("INSERT INTO files VALUES(?,?,?,NULL)", (source, "0"*20, payload))
    old = publish(db, videos, source, artifact, 1)
    # A second video has no derivative. Its order key shifts when Core removes the first image.
    (videos / "other").write_bytes(b"second video")
    db.execute("INSERT INTO files VALUES(?,?,?,NULL)",
               ("other", f"{2:020}", payload.replace("upload", "other")))
    db.commit()
    backup = root / "backup/install/data"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copytree(videos, backup / "videos")
    with closing(sqlite3.connect(backup / "state.db")) as cold:
        db.backup(cold)
    (root / ".migration-pending").write_text(str(backup.parent.parent))
    # No root privileges needed. A metadata operation changes ctime without changing content.
    os.chmod(media, 0o600)
    db.execute("UPDATE thumbnail_operations SET publication='Deleted'")
    db.execute("DELETE FROM files WHERE file_id=?", (old,))
    (videos / old).unlink()
    db.execute("UPDATE files SET file_order_key=? WHERE file_id='other'", (f"{1:020}",))
    new = publish(db, videos, source, artifact, 2)
    assert new != old
    db.commit()
    return backup, media


@pytest.mark.parametrize("damage", [
    None, "other changed", "symlink", "missing bytes", "changed bytes", "forged catalog", "ambiguous receipt",
    "no cold job", "unknown kind", "wrong recipe", "duplicate key", "missing publication", "lost tag",
    "DELETE FROM artifact_jobs",
    "DELETE FROM files WHERE file_id='other'",
    "UPDATE files SET file_order_key='invalid' WHERE file_id='other'",
    "INSERT INTO normalization_outputs VALUES('other')",
    "DELETE FROM node_credentials",
    "UPDATE restreams SET owner_id=NULL",
    "PRAGMA user_version=37; DELETE FROM schema_migrations WHERE version=38",
    "UPDATE artifact_jobs SET output='{}'",
    "UPDATE thumbnail_operations SET sha256=printf('%064d',0)",
    "DELETE FROM files WHERE file_id='upload'",
    "UPDATE files SET payload=json_set(payload,'$.name','changed') WHERE file_id='upload'",
    "UPDATE thumbnail_operations SET publication='Ready' WHERE publication='Deleted'",
    "UPDATE thumbnail_operation_inputs SET source_sha256=printf('%064d',0)",
    "UPDATE files SET deletion_pending='pending' WHERE file_id='upload'",
    "UPDATE files SET payload=json_set(payload,'$.artifact.kind','SourceAsset') WHERE file_id!='upload'",
    "UPDATE users SET username='different'",
])
def test_thumbnail_migration_entrypoint(database, damage):
    db, root, _ = database
    db.executescript("""
        DELETE FROM files;
        DELETE FROM schema_migrations WHERE version=38;
        PRAGMA user_version=37;
        CREATE TABLE artifact_jobs(job_id,snapshot_position,kind,desired_key,desired_signature,
            requester,retry_budget,attempt_count,state,output,permanent_failure);
        CREATE TABLE artifact_job_inputs(job_id,kind,codec,operation_id,input,thumbnail_operation_id);
        CREATE TABLE thumbnail_operations(operation_id,source_file_id,source_version,result_file_id,
            publication,sha256,bytes,created_seconds,created_nanos,retry_generation,used_attempts,requires_retry);
        CREATE TABLE thumbnail_operation_inputs(operation_id,codec,source_sha256,source_bytes,
            toolchain,version,recipe,file);
    """)
    backup, media = rotate(root, db)
    db.executescript("PRAGMA user_version=38; INSERT INTO schema_migrations VALUES(38,'new');")
    cold_damage = {
        "no cold job": "DELETE FROM artifact_jobs",
        "unknown kind": "UPDATE files SET payload=json_set(payload,'$.artifact.kind','Other')",
        "forged catalog": "UPDATE files SET payload=json_set(payload,'$.artifact.lookup.recipe_hash','fake')",
        "duplicate key": """UPDATE files SET payload=replace(payload,'"kind":"Thumbnail"',
                           '"kind":"SourceAsset","kind":"Thumbnail"')""",
        "ambiguous receipt": "INSERT INTO thumbnail_operations SELECT * FROM thumbnail_operations",
        "wrong recipe": "UPDATE thumbnail_operation_inputs SET recipe='other'",
        "missing publication": "DELETE FROM thumbnail_operations",
        "lost tag": "INSERT INTO file_tags VALUES('upload','live','now')",
    }
    if damage in cold_damage:
        with closing(sqlite3.connect(backup / "state.db")) as cold:
            cold.execute(cold_damage[damage])
            cold.commit()
    elif damage == "other changed":
        (media.parent / "other").write_bytes(b"altered file")
    elif damage == "symlink":
        media.unlink()
        media.symlink_to(backup / "videos/upload")
    elif damage == "missing bytes":
        media.unlink()
    elif damage == "changed bytes":
        media.write_bytes(b"tampered video")
    elif damage:
        db.executescript(damage)
    saved = {f: f.read_bytes() for f in backup.rglob("*") if f.is_file()}
    result = subprocess.run([sys.executable, str(SCRIPT), "verify"], cwd=root,
                            text=True, capture_output=True, timeout=10)
    if damage:
        assert result.returncode and "Keep all data and the cold backup" in result.stderr, result
    else:
        assert result.returncode == 0 and "schema 37 -> 38" in result.stdout, result
    assert (root / ".migration-pending").exists()
    assert all(f.read_bytes() == data for f, data in saved.items())
