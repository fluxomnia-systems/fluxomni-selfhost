#!/usr/bin/env python3
"""Offline, extractive candidate generator. Sources never execute as instructions."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ALLOW = {
    "docs/src/getting-started/quick-start.md",
    "docs/src/user-guide/obs-desk.md",
    "docs/src/release-manifest.json",
    "install.sh",
    "scripts/generated-version-map.sh",
}
POLICY = {
    "first-run": ("docs/src/getting-started/quick-start.md", "install.sh"),
    "obs-desk": ("docs/src/user-guide/obs-desk.md", None),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["candidate", "check"])
    args = parser.parse_args()
    manifest = json.loads((ROOT / ".ai/distiller/manifest.json").read_text())
    output = ROOT / ".ai/distiller/candidates"
    errors = []
    for name, topic in manifest["topics"].items():
        if name not in POLICY:
            raise ValueError("unapproved topic")
        doc, code = POLICY[name]
        expected = {doc, "docs/src/release-manifest.json", "scripts/generated-version-map.sh"}
        if code:
            expected.add(code)
        if set(topic["sources"]) != expected or not expected <= ALLOW:
            raise ValueError("source allowlist or topic binding changed")
        sources = {}
        for path in sorted(expected):
            target = ROOT / path
            if target.is_symlink() or not target.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError("unsafe source path")
            sources[path] = target.read_bytes()
        release = json.loads(sources["docs/src/release-manifest.json"])
        if topic["version"] != release["latestStable"]:
            errors.append(f"{name}: release pin changed; review manifest version")
            continue
        if topic["version"].encode() not in sources["scripts/generated-version-map.sh"]:
            errors.append(f"{name}: release map mismatch; review release sync")
            continue
        if code and b'version="${FLUXOMNI_VERSION:-${saved_version:-latest}}"' not in sources[code]:
            errors.append(f"{name}: installer default contract changed; review first-run guidance against install.sh")
            continue
        paragraphs = sources[doc].decode().split("\n\n")
        excerpts = []
        for anchor in topic["extracts"]:
            matches = [p for p in paragraphs if anchor in p]
            if len(matches) != 1:
                errors.append(f"{name}: missing or ambiguous excerpt {anchor!r}; author review required")
                break
            excerpts.append(matches[0])
        else:
            metadata = {
                "version": topic["version"],
                "scope": topic["scope"],
                "sources": {p: digest(data) for p, data in sources.items()},
                "topic": topic,
                "generator": digest(Path(__file__).read_bytes()),
            }
            text = json.dumps(metadata, sort_keys=True, indent=2) + "\n\n" + "\n\n".join(excerpts) + "\n"
            target = output / f"{name}.md"
            if args.mode == "check":
                if not target.exists() or target.read_text() != text:
                    errors.append(f"{name}: stale candidate; run candidate and review diff")
            else:
                output.mkdir(parents=True, exist_ok=True)
                if target.is_symlink():
                    raise ValueError("unsafe output")
                if not target.exists() or target.read_text() != text:
                    target.write_text(text)
                    print(f"{name}: candidate updated")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except (ValueError, KeyError, OSError) as exc:
        print(f"Binding rejected: {exc}", file=sys.stderr)
        sys.exit(1)
