"""Capacity upgrade proofs over real SQLite and bounded service transitions."""

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parents[1] / "scripts/capacity-upgrade.py"
spec = importlib.util.spec_from_file_location("capacity_upgrade", MODULE)
assert spec is not None and spec.loader is not None
upgrade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upgrade)


def write_ledger(path, initialized=False, claims=None, enabled=False):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS assignment_snapshots(assignment_snapshot_id TEXT, snapshot_key TEXT, payload TEXT)")
        connection.execute("CREATE TABLE IF NOT EXISTS restreams(payload TEXT)")
        connection.execute("DELETE FROM assignment_snapshots")
        snapshot = {"capacity_reservations": claims or []}
        if initialized is not None:
            snapshot["capacity_initialized"] = initialized
        connection.execute("INSERT INTO assignment_snapshots VALUES('current','current',?)", (json.dumps(snapshot),))
        connection.execute("DELETE FROM restreams")
        connection.execute("INSERT INTO restreams VALUES(?)", (json.dumps({"id": "saved-route", "enabled": enabled}),))


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "state.db"
    write_ledger(path)
    return path


# @lat: [[installation#Capacity marker classification tests]]
@pytest.mark.parametrize("initialized", [True, False, None])
@pytest.mark.parametrize("claims", [[], [{"reserved": "unknown"}]])
def test_initial_mode_never_reinitializes_an_initialized_ledger(database, initialized, claims):
    write_ledger(database, initialized, claims)
    before = database.read_bytes()
    if initialized:
        with pytest.raises(upgrade.UpgradeError, match="already initialized"):
            upgrade.require_mode(database, "initial")
    else:
        upgrade.require_mode(database, "initial")
    assert database.read_bytes() == before


# @lat: [[installation#Capacity drain proof tests]]
@pytest.mark.parametrize("initialized,claims,enabled", [(False, [], False), (True, [{"state": "retiring"}], False), (True, [], True)])
def test_later_upgrade_refuses_every_unproven_drain(database, initialized, claims, enabled):
    write_ledger(database, initialized, claims, enabled)
    with pytest.raises(upgrade.UpgradeError, match="zero reservations"):
        upgrade.require_mode(database, "drained")


# @lat: [[installation#Capacity empty ledger serialization tests]]
def test_initialized_empty_ledger_omits_claims_and_reads_committed_wal(database):
    with sqlite3.connect(database) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("UPDATE assignment_snapshots SET payload = ?", (json.dumps({"capacity_initialized": True}),))
        writer.commit()
        upgrade.require_mode(database, "drained")
        with pytest.raises(upgrade.UpgradeError):
            upgrade.require_mode(database, "initial")


def test_normalized_ledger_takes_precedence_over_legacy_payload(database):
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE execution_control(singleton INTEGER, capacity_initialized INTEGER)")
        connection.execute("CREATE TABLE capacity_claims(claim_id TEXT)")
        connection.execute("INSERT INTO execution_control VALUES(1, 1)")
    upgrade.require_mode(database, "drained")
    with pytest.raises(upgrade.UpgradeError, match="already initialized"):
        upgrade.require_mode(database, "initial")
    with sqlite3.connect(database) as connection:
        connection.execute("INSERT INTO capacity_claims VALUES('retiring')")
    with pytest.raises(upgrade.UpgradeError, match="zero reservations"):
        upgrade.require_mode(database, "drained")


def test_partial_normalized_ledger_fails_closed(database):
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE capacity_claims(claim_id TEXT)")
    with pytest.raises(upgrade.UpgradeError, match="Incomplete capacity ledger"):
        upgrade.require_mode(database, "initial")


@pytest.mark.parametrize("payload", ['null', '[]', '{bad', '{"capacity_initialized":"true"}', '{"capacity_reservations":{}}'])
def test_malformed_state_is_never_an_empty_ledger(database, payload):
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE assignment_snapshots SET payload=?", (payload,))
    with pytest.raises(upgrade.UpgradeError):
        upgrade.require_mode(database, "initial")


# @lat: [[installation#Capacity storage binding tests]]
def test_bind_resolution_refuses_ambiguous_or_custom_storage(tmp_path):
    service = {"environment": {"FLUXOMNI_APP_ROOT": "/data"}, "volumes": [{"type": "bind", "source": str(tmp_path), "target": "/data"}]}
    assert upgrade.database_path(service) == tmp_path / "state.db"
    for change in [
        {"command": ["--app-root", "/different"]},
        {"entrypoint": ["custom"]},
        {"volumes": [{"type": "volume", "source": "named", "target": "/data"}]},
        {"volumes": [*service["volumes"], {"type": "bind", "source": str(tmp_path), "target": "/data/state.db"}]},
        {"environment": {"FLUXOMNI_APP_ROOT": "./data"}},
        {"environment": {"FLUXOMNI_APP_ROOT": "/data", "FLUXOMNI_DB_URL": "sqlite://elsewhere"}},
    ]:
        with pytest.raises(upgrade.UpgradeError):
            upgrade.database_path({**service, **change})
    linked = tmp_path / "linked"
    linked.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(upgrade.UpgradeError):
        upgrade.database_path({**service, "volumes": [{"type": "bind", "source": str(linked), "target": "/data"}]})


class Lifecycle:
    def __init__(self, path, fail_api=False, fail_persist=False, grow_on_freeze=False):
        self.path = path
        self.events = []
        self.environment = {"FLUXOMNI_APP_ROOT": "/data"}
        self.fail_api = fail_api
        self.fail_persist = fail_persist
        self.grow_on_freeze = grow_on_freeze

    def config(self):
        return {"services": {"control-plane": {"environment": {"FLUXOMNI_APP_ROOT": "/data"}, "volumes": [{"type": "bind", "source": str(self.path.parent), "target": "/data"}]}, "media-node": {}, "frontend": {}, "watchtower": {}}}

    def owner(self):
        return self.path, self.environment

    def compose(self, *args, **kwargs):
        self.events.append(args)
        if args == ("stop", "--timeout", "30", "control-plane") and self.grow_on_freeze:
            write_ledger(self.path, True, enabled=True)
            self.grow_on_freeze = False

    def start_control_plane(self, config, acknowledgement=False):
        self.events.append(("candidate", acknowledgement))
        if acknowledgement:
            self.environment["FLUXOMNI_CAPACITY_UPGRADE_STOPPED"] = "true"
            if not self.fail_persist:
                write_ledger(self.path, True)
        else:
            self.environment.pop("FLUXOMNI_CAPACITY_UPGRADE_STOPPED", None)

    def api_ready(self, node_id):
        self.events.append(("api",))
        if self.fail_api:
            raise upgrade.UpgradeError("API not ready")

    def stopped(self, service):
        self.events.append(("stopped", service))


# @lat: [[installation#Capacity initialization ordering tests]]
def test_initial_upgrade_proves_persistence_and_removes_ack_before_execution(database):
    docker = Lifecycle(database)
    upgrade.maintenance(docker, "initial", str(database))
    assert docker.events == [
        ("stop", "--timeout", "30", "watchtower", "frontend"),
        ("stop", "--timeout", "30", "media-node"),
        ("stopped", "media-node"),
        ("stop", "--timeout", "30", "control-plane"),
        ("candidate", True), ("api",),
        ("stop", "--timeout", "30", "control-plane"),
        ("candidate", False), ("api",),
        ("up", "-d", "--no-deps", "media-node", "frontend"),
    ]
    assert "FLUXOMNI_CAPACITY_UPGRADE_STOPPED" not in docker.environment
    assert upgrade.read_ledger(database)[0] is True


def test_optional_services_start_at_their_maintenance_boundaries(database):
    class WithOverlays(Lifecycle):
        def config(self):
            config = super().config()
            config["services"].update(garage={}, **{"garage-init": {}, "caddy": {}})
            return config

    docker = WithOverlays(database)
    upgrade.maintenance(docker, "initial", str(database))
    events = docker.events
    assert events.index(("up", "-d", "--wait", "garage")) < events.index(
        ("run", "--rm", "--no-deps", "garage-init")
    ) < events.index(("candidate", True))
    assert events[-2:] == [
        ("up", "-d", "--no-deps", "media-node", "frontend"),
        ("up", "-d", "--no-deps", "caddy"),
    ]


# @lat: [[installation#Capacity initialization failure tests]]
@pytest.mark.parametrize("failure", ["fail_api", "fail_persist"])
def test_failed_initialization_never_starts_execution_or_rolls_back_data(database, failure):
    docker = Lifecycle(database, **{failure: True})
    with pytest.raises(upgrade.UpgradeError):
        upgrade.maintenance(docker, "initial", str(database))
    assert not any(event[0] in ("up", "start") for event in docker.events)
    assert database.exists()
    assert ("stop", "--timeout", "30", "control-plane") == docker.events[-2 if failure == "fail_api" else -1]
    if failure == "fail_api":
        assert docker.events[-1] == ("stopped", "control-plane")


# @lat: [[installation#Capacity frozen drain tests]]
def test_demand_arriving_before_writer_stop_keeps_old_execution_available(database):
    write_ledger(database, True)
    docker = Lifecycle(database, grow_on_freeze=True)
    with pytest.raises(upgrade.UpgradeError, match="zero reservations"):
        upgrade.maintenance(docker, "drained", str(database))
    assert ("stop", "--timeout", "30", "media-node") not in docker.events
    assert docker.events[-1] == ("start", "control-plane")


def test_invalid_persisted_labels_block_the_candidate_without_editing_sqlite(database):
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE media_nodes(media_node_id TEXT, payload TEXT)")
        for node, labels in [
            ("old-node", ["a" * 84, "b" * 90]),
            ("another-node", ["", "a,b", "x\u0085"]),
            ("valid-node", ["é" * 70]),
        ]:
            connection.execute("INSERT INTO media_nodes VALUES(?,?)", (node, json.dumps({"labels": labels})))
    before = database.read_bytes()
    docker = Lifecycle(database)
    with pytest.raises(upgrade.UpgradeError) as error:
        upgrade.maintenance(docker, "initial", str(database))
    message = str(error.value)
    assert "v26.4.1 cannot load" in message and "toolchain field" in message
    assert "'old-node': label lengths 84, 90" in message
    assert "'another-node': label lengths 0, 3, 2" in message
    assert "valid-node" not in message
    assert docker.events == []
    assert database.read_bytes() == before


@pytest.mark.parametrize("log_failure", [False, True])
def test_admission_timeout_reports_candidate_log_tail(monkeypatch, log_failure):
    docker = upgrade.Docker(["docker"], 0)
    calls = []

    def compose(*args, **kwargs):
        calls.append((args, kwargs))
        if args[0] == "exec" or log_failure:
            raise upgrade.UpgradeError("unavailable")
        return "control-plane | Failed to load media-node projection\n"

    monkeypatch.setattr(docker, "compose", compose)
    with pytest.raises(upgrade.UpgradeError, match="admission API did not become ready") as error:
        docker.api_ready("media-node-1")
    assert calls[-1] == (("logs", "--no-color", "--tail=80", "control-plane"), {"timeout": 10, "include_stderr": True})
    assert ("no logs available" if log_failure else "Failed to load media-node projection") in str(error.value)


def test_candidate_mount_change_is_rejected_before_any_stop(database, tmp_path):
    write_ledger(database, True)
    docker = Lifecycle(database)
    docker.owner = lambda: (tmp_path / "wrong.db", docker.environment)
    with pytest.raises(upgrade.UpgradeError):
        upgrade.maintenance(docker, "drained", str(database))
    assert docker.events == []


def test_failed_candidate_mount_check_stops_acknowledged_control_plane(database, tmp_path):
    docker = Lifecycle(database)
    observations = iter([database, tmp_path / "wrong.db"])
    docker.owner = lambda: (next(observations), docker.environment)
    with pytest.raises(upgrade.UpgradeError):
        upgrade.maintenance(docker, "initial", str(database))
    assert docker.events[-2:] == [("stop", "--timeout", "30", "control-plane"), ("stopped", "control-plane")]
    assert not any(event[0] in ("up", "start") for event in docker.events)


class FreshProbe:
    def __init__(self, root, containers=''):
        self.root = root
        self.containers = containers

    def run(self, *args):
        return 'default' if args == ('context', 'show') else 'unix:///var/run/docker.sock'

    def config(self):
        service = {'environment': {'FLUXOMNI_APP_ROOT': '/data'}, 'volumes': [
            {'type': 'bind', 'source': str(self.root), 'target': '/data'},
        ]}
        return {'services': {'control-plane': service, 'media-node': service}}

    def compose(self, *args):
        assert args == ('ps', '--all', '--quiet')
        return self.containers


def test_fresh_retry_requires_absent_containers_and_empty_storage(tmp_path):
    docker = FreshProbe(tmp_path)
    upgrade.fresh_preflight(docker, 'full')
    path = tmp_path / 'state.db'
    path.touch()
    upgrade.fresh_preflight(docker, 'full')
    for suffix in ['-wal', '-shm']:
        sidecar = tmp_path / ('state.db' + suffix)
        sidecar.touch()
        with pytest.raises(upgrade.UpgradeError):
            upgrade.fresh_preflight(docker, 'full')
        sidecar.unlink()
    for payload in [b'unknown database', b'{"capacity_initialized":true}']:
        path.write_bytes(payload)
        with pytest.raises(upgrade.UpgradeError):
            upgrade.fresh_preflight(docker, 'full')
    path.write_bytes(b'')
    docker.containers = 'created-or-established-container'
    with pytest.raises(upgrade.UpgradeError):
        upgrade.fresh_preflight(docker, 'full')


# @lat: [[installation#Private upgrade readiness tests]]
@pytest.mark.parametrize("protected", [False, True])
def test_private_probe_accepts_both_login_modes(monkeypatch, protected):
    docker = upgrade.Docker(["docker"], 0)
    operations = []

    def compose(*args, **kwargs):
        assert args[:3] == ("exec", "-T", "control-plane")
        if args[3:5] == ("fluxomni-control-plane", "deployment-check"):
            request = json.loads(args[5])
            operations.append(request)
            if request["op"] == "ready":
                return '{"version": 1}'
            # A node can be offline during the stopped upgrade window.
            return '{"id":"studio","healthy":false,"controlConnected":false}'
        assert args[3] == "curl"
        assert args[-1] == "http://127.0.0.1:80/api/auth/status"
        assert not any("authorization" in arg.lower() for arg in args)
        return json.dumps({"authRequired": protected})

    monkeypatch.setattr(docker, "compose", compose)
    docker.api_ready("studio")
    assert operations == [{"op": "ready"}, {"op": "node", "node": "studio"}]


@pytest.mark.parametrize(("ready", "node", "status"), [
    ({"version": True}, {}, {"authRequired": True}),
    ({"version": 2}, {}, {"authRequired": False}),
    ({"version": 1}, {"id": "other"}, {"authRequired": True}),
    ({"version": 1}, {}, {"authRequired": "false"}),
    ({"version": 1}, {}, {"message": "Authentication required"}),
])
def test_invalid_private_or_http_evidence_blocks_upgrade(monkeypatch, ready, node, status):
    docker = upgrade.Docker(["docker"], 0)
    responses = iter([ready, node, status])

    def compose(*args, **kwargs):
        return "" if args[0] == "logs" else json.dumps(next(responses))

    monkeypatch.setattr(docker, "compose", compose)
    with pytest.raises(upgrade.UpgradeError, match="admission API did not become ready"):
        docker.api_ready("studio")


@pytest.mark.parametrize("mode", ["drained", "initial"])
def test_garage_disable_rechecks_upload_after_control_plane_stop(database, monkeypatch, mode):
    if mode == "drained":
        write_ledger(database, True)
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE files(payload TEXT)")
    upgrade.require_unused_garage(database)
    monkeypatch.setenv("FLUXOMNI_UPGRADE_GARAGE", "off")

    class UploadDuringUpgrade(Lifecycle):
        def compose(self, *args, **kwargs):
            super().compose(*args, **kwargs)
            if args == ("stop", "--timeout", "30", "control-plane"):
                with sqlite3.connect(database) as db:
                    db.execute("INSERT INTO files VALUES (?)", ('{"artifact":{"location":{"location_type":"ObjectStorage"}}}',))

    docker = UploadDuringUpgrade(database)
    with pytest.raises(upgrade.UpgradeError, match="still uses object storage"):
        upgrade.maintenance(docker, mode, str(database))
    assert not any(event[0] == "candidate" for event in docker.events)
    if mode == "drained":
        assert ("start", "control-plane") in docker.events
        assert ("stop", "--timeout", "30", "media-node") not in docker.events


def hls_fixture(data):
    app = "/app/fluxomni-data"
    node = {
        "environment": {"FLUXOMNI_APP_ROOT": app, "FLUXOMNI_SRS_HTTP_DIR": app + "/srs-http"},
        "volumes": [{"type": "bind", "source": str(data), "target": app}],
    }
    root = data / "srs-http"
    root.mkdir()
    (root / "stream.ts").write_bytes(b"segment")
    ledger = data / "hls-ownership.json"
    ledger.write_text(json.dumps({"version": 1, "device": root.stat().st_dev,
                                  "inode": root.stat().st_ino, "entries": []}))
    return node, root, ledger


def test_restored_hls_preserves_pair_and_keeps_current_cache(tmp_path):
    node, root, ledger = hls_fixture(tmp_path)
    original = ledger.read_bytes()
    upgrade.isolate_restored_hls(tmp_path, node)
    assert (root / "stream.ts").read_bytes() == b"segment"
    root.rename(tmp_path / "previous")
    root.mkdir()
    (root / "stream.ts").write_bytes(b"restored")
    upgrade.isolate_restored_hls(tmp_path, node)
    upgrade.isolate_restored_hls(tmp_path, node)
    saved, = tmp_path.glob(".restored-hls-*")
    assert (saved / ledger.name).read_bytes() == original
    assert (saved / root.name / "stream.ts").read_bytes() == b"restored"
    assert not root.exists() and not ledger.exists()


def test_hls_rejects_symlink_and_invalid_ledger(tmp_path):
    node, root, ledger = hls_fixture(tmp_path)
    root.rename(tmp_path / "other")
    root.symlink_to(tmp_path / "other")
    with pytest.raises(upgrade.UpgradeError):
        upgrade.isolate_restored_hls(tmp_path, node)
    root.unlink()
    ledger.write_text("{}")
    with pytest.raises(upgrade.UpgradeError):
        upgrade.isolate_restored_hls(tmp_path, node)
    assert ledger.exists() and (tmp_path / "other" / "stream.ts").exists()


@pytest.mark.parametrize("refuse", [True, False])
def test_drained_root_verify_before_restart(tmp_path, monkeypatch, refuse):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    path = tmp_path / "data/state.db"
    write_ledger(path, initialized=True)
    marker = tmp_path / ".migration-pending"
    marker.write_text("backup")
    verifier = tmp_path / "verify.py"
    verifier.write_text(
        "import sys\nfrom pathlib import Path\n"
        "assert sys.argv[1:] == ['verify']\n"
        "Path('verified').write_text(Path('.migration-pending').read_text())\n"
        f"sys.exit({int(refuse)})\n"
    )

    class Migration(Lifecycle):
        def stopped(self, service, *, require_owner=False):
            if require_owner:
                self.events.append(("check", service, Path("verified").exists()))
            else:
                super().stopped(service)

    docker = Migration(path)
    if refuse:
        with pytest.raises(upgrade.UpgradeError, match="Cold migration verification failed"):
            upgrade.maintenance(docker, "drained", str(path), str(verifier))
    else:
        upgrade.maintenance(docker, "drained", str(path), str(verifier))
    assert Path("verified").read_text() == marker.read_text() == "backup"
    start = docker.events.index(("candidate", False))
    expected = [
        ("candidate", False), ("api",), ("stop", "--timeout", "30", "control-plane"),
        ("check", "control-plane", False), ("check", "media-node", False),
    ]
    if refuse:
        expected.extend([
            ("stop", "--timeout", "30", "control-plane"), ("check", "control-plane", True),
            ("stop", "--timeout", "30", "media-node"), ("check", "media-node", True),
        ])
    else:
        expected.extend([
            ("check", "control-plane", True), ("check", "media-node", True),
            ("candidate", False), ("api",),
            ("up", "-d", "--no-deps", "media-node", "frontend"),
        ])
    assert docker.events[start:] == expected


@pytest.mark.parametrize("ids,status", [("", "exited"), ("one two", "exited"),
                                        ("one", "running"), ("one", "restarting")])
def test_missing_or_active_migration_container_refused(monkeypatch, ids, status):
    docker = upgrade.Docker(["docker"], 90)
    monkeypatch.setattr(docker, "compose", lambda *args: ids)
    monkeypatch.setattr(docker, "run", lambda *args: json.dumps(
        [{"State": {"Status": status, "Running": status == "running"}}]))
    with pytest.raises(upgrade.UpgradeError):
        docker.stopped("control-plane", require_owner=True)


@pytest.mark.parametrize("failure", ["drain", "media stop", "api", "storage", "cleanup"])
def test_root_migration_failure_stops_both_writers(tmp_path, monkeypatch, failure):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "data/state.db"
    path.parent.mkdir()
    write_ledger(path, initialized=True)
    marker = tmp_path / ".migration-pending"
    marker.write_text("backup")
    verifier = tmp_path / "verify.py"
    verifier.write_text("raise AssertionError('verification reached')")

    class Fault(Lifecycle):
        started = False
        failed_stop = False

        def owner(self):
            if self.started and failure == "storage":
                return tmp_path / "other.db", self.environment
            return super().owner()

        def compose(self, *args, **kwargs):
            super().compose(*args, **kwargs)
            if args[0] == "stop" and args[-1] == "media-node" and failure == "media stop" and not self.failed_stop:
                self.failed_stop = True
                raise upgrade.UpgradeError("media stop failed")
            if args[-1] == "control-plane" and self.started and failure == "cleanup":
                raise upgrade.UpgradeError("stop failed")

        def start_control_plane(self, config, acknowledgement=False):
            self.started = True
            super().start_control_plane(config, acknowledgement)

        def stopped(self, service, *, require_owner=False):
            self.events.append(("checked", service, require_owner))

    docker = Fault(path, fail_api=failure in ("api", "cleanup"), grow_on_freeze=failure == "drain")
    expected = {"drain": "zero", "media stop": "media stop failed", "api": "API not ready",
                "storage": "storage differs", "cleanup": "Stop manually: control-plane"}
    with pytest.raises(upgrade.UpgradeError, match=expected[failure]):
        upgrade.maintenance(docker, "drained", str(path), str(verifier))
    assert not any(event[0] in ("start", "up") for event in docker.events)
    cleanup = [("stop", "--timeout", "30", "control-plane")]
    if failure != "cleanup":
        cleanup.append(("checked", "control-plane", True))
    cleanup.extend([("stop", "--timeout", "30", "media-node"), ("checked", "media-node", True)])
    assert docker.events[-len(cleanup):] == cleanup
    assert marker.read_text() == "backup"
