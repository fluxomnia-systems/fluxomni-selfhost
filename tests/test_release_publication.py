import importlib.util
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "scripts/check-release-publication.py"
spec = importlib.util.spec_from_file_location("release_publication", MODULE)
assert spec is not None and spec.loader is not None
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)

MANIFEST = {
    "latestStable": "v26.4.1",
    "releases": {
        "v26.4.1": {"selfhostRef": "v26.4.1"},
        "v26.3.2": {"selfhostRef": "v26.3.2", "installerBundleRef": "a" * 40, "installerPath": "install.sh"},
    },
}


def test_all_stable_tags_and_matching_assets_are_required():
    calls = []

    def available(ref, path):
        calls.append((ref, path))
        return True

    assert publication.publication_errors(MANIFEST, {"v26.4.1", "v26.3.2"}, available) == []
    assert calls == [("v26.4.1", "scripts/install-runtime.sh"), ("a" * 40, "install.sh")]
    errors = publication.publication_errors(MANIFEST, set(), available)
    assert any("latestStable v26.4.1 has no published" in error for error in errors)
    assert any("selfhostRef v26.3.2 has no published" in error for error in errors)


def test_a_published_tag_without_its_installer_does_not_pass():
    errors = publication.publication_errors(MANIFEST, {"v26.4.1", "v26.3.2"}, lambda ref, _: ref != "v26.4.1")
    assert len(errors) == 1
    assert "v26.4.1/scripts/install-runtime.sh did not return HTTP 200" in errors[0]


def test_core_archive_is_fixed_and_every_installer_remains_required():
    import copy
    import json

    root = MODULE.parents[1]
    sync_spec = importlib.util.spec_from_file_location("sync", root / "scripts/sync-release-from-fluxomni.py")
    sync = importlib.util.module_from_spec(sync_spec)
    sync_spec.loader.exec_module(sync)
    old = json.loads((root / "docs/src/release-manifest.json").read_text())
    latest = old["latestStable"]
    incoming = {"latestStable": latest, "releases": {latest: old["releases"][latest]}}
    merged = sync.merge_manifest(old, incoming)
    assert sync.merge_manifest(merged, incoming) == merged
    archive = merged["archivedCoreReleases"]
    # Reconstruct the exact pre-migration block from the preserved metadata.
    previous = copy.deepcopy(merged)
    for version, entry in previous.pop("archivedCoreReleases").items():
        entry.update(selfhostRef=version, installerPath="install.sh")
        if "api" in entry:
            entry.update(docsStablePath="/", docsVersionPath=f"/{version}/")
        previous["releases"][version] = entry
    assert sync.merge_manifest(previous, incoming) == merged
    import pytest
    previous["releases"]["v26.3.1"]["installerBundleRef"] = "a" * 40
    with pytest.raises(ValueError, match="provenance"):
        sync.merge_manifest(previous, incoming)
    with pytest.raises(ValueError, match="cannot also"):
        sync.merge_manifest(merged, {"latestStable": "v26.3.1", "releases": {"v26.3.1": {}}})
    assert set(archive) == set(sync.CORE_HISTORY)
    assert all("selfhostRef" not in entry and "installerPath" not in entry for entry in archive.values())
    tags = set(merged["releases"])
    assert {"v26.3.2", "v26.4.0", "v26.4.1", latest} <= tags
    calls = []
    assert not publication.publication_errors(merged, tags, lambda ref, path: calls.append((ref, path)) or True)
    assert len(calls) == len(tags)
    lost = dict(merged)
    del lost["archivedCoreReleases"]
    assert publication.publication_errors(lost, tags, lambda *_: True)
    for version in {"v26.3.2", "v26.4.0", "v26.4.1"}:
        wrong = copy.deepcopy(merged)
        wrong["releases"][version]["installerBundleRef"] = "b" * 40
        assert publication.publication_errors(wrong, tags, lambda *_: True)
    for name in set(archive) | {entry["coreVersion"] for entry in archive.values()}:
        assert publication.publication_errors(merged, tags | {name}, lambda *_: True)
    future = copy.deepcopy(merged)
    future["latestStable"] = "v27.1.0"
    future["releases"]["v27.1.0"] = {"selfhostRef": "v27.1.0"}
    future["releases"].setdefault("v26.4.2", {"selfhostRef": "v26.4.2"})
    assert publication.publication_errors(future, tags | {"v26.4.2"}, lambda *_: True)
    assert not publication.publication_errors(future, set(future["releases"]), lambda *_: True)
    del future["releases"]["v26.4.2"]
    assert publication.publication_errors(future, set(future["releases"]), lambda *_: True)
    for version in tags:
        assert publication.publication_errors(merged, tags - {version}, lambda *_: True)
        entry = merged["releases"][version]
        bundle = entry.get("installerBundleRef", version)
        assert publication.publication_errors(merged, tags, lambda ref, _: ref != bundle)
        tampered = copy.deepcopy(merged)
        tampered["archivedCoreReleases"][version] = tampered["releases"].pop(version)
        assert publication.publication_errors(tampered, tags, lambda *_: True)
    assert publication.publication_errors(dict(merged, latestStable="v26.3.1"), tags, lambda *_: True)
    altered = copy.deepcopy(merged)
    altered["archivedCoreReleases"]["v26.2.4"]["installerPath"] = "install.sh"
    assert publication.publication_errors(altered, tags, lambda *_: True)
