import runpy
import sqlite3
from pathlib import Path

import pytest

migration = runpy.run_path(str(Path(__file__).parents[1] / "scripts/migrate-installation.py"))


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
            CREATE TABLE files(file_id);
            INSERT INTO files VALUES(3);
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
