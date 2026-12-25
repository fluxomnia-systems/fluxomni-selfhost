#!/usr/bin/env python3
"""Offline, extractive candidate generator. Sources never execute as instructions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import os
import re

ROOT = Path(__file__).resolve().parents[1]
POLICY = {'first-run': ['docs/src/getting-started/quick-start.md', 'install.sh', 'docs/src/getting-started/first-stream.md'],
 'obs-desk': ['docs/src/user-guide/obs-desk.md'],
 'diagnostics': ['docs/src/getting-started/troubleshooting.md',
                 'docs/src/getting-started/monitoring.md',
                 'docs/src/user-guide/attention.md'],
 'playlist-management': ['docs/src/user-guide/routes.md',
                         'docs/src/user-guide/rundowns.md',
                         'docs/src/user-guide/artifacts.md',
                         'docs/src/api/workflows.md',
                         'docs/src/api/schema.graphql'],
 'route-setup': ['docs/src/getting-started/first-stream.md',
                 'docs/src/user-guide/routes.md',
                 'docs/src/api/workflows.md',
                 'docs/src/api/schema.graphql'],
 'add-media-node': ['docs/src/getting-started/quick-start.md',
                    'docs/src/getting-started/private-nodes.md',
                    'docs/src/getting-started/troubleshooting.md'],
 'fleet-recovery': ['docs/src/user-guide/fleet.md',
                    'docs/src/getting-started/capacity-upgrades.md',
                    'docs/src/getting-started/backup.md',
                    'docs/src/api/workflows.md',
                    'docs/src/api/schema.graphql'],
 'agent-access': ['docs/src/api/mcp.md', 'docs/src/getting-started/connect.md',
                  'docs/src/api/auth.md',
                  'docs/src/api/errors.md',
                  'docs/src/api/workflows.md']}
COMMON = {"docs/src/release-manifest.json", "scripts/generated-version-map.sh"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["candidate", "check", "promote"])
    args = parser.parse_args()
    manifest = json.loads((ROOT / ".ai/distiller/manifest.json").read_text())
    output = ROOT / ".ai/distiller/candidates"
    errors = []
    published = {}
    for name, topic in manifest["topics"].items():
        if name not in POLICY:
            raise ValueError("unapproved topic")
        doc = POLICY[name][0]
        expected = set(POLICY[name]) | COMMON
        if set(topic["sources"]) != expected:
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
        if name == "first-run" and b'version="${FLUXOMNI_VERSION:-${saved_version:-latest}}"' not in sources["install.sh"]:
            errors.append(f"{name}: installer default contract changed; review first-run guidance against install.sh")
            continue
        guide = topic["guide"]
        excerpts = ["\n".join(f"- **{key}** — {guide[key]}" for key in
                              ("Purpose", "Prerequisites", "Inspect", "Actions", "Verify", "Recovery"))]
        selections = topic.get("sections", [])
        if not selections:
            selections = [{"source": doc, "anchor": anchor} for anchor in topic["extracts"]]
        for selection in selections:
            path = selection["source"]
            if path not in expected or not path.endswith(".md"):
                raise ValueError("unapproved excerpt source")
            content = sources[path].decode()
            if "heading" in selection:
                heading = selection["heading"]
                lines = content.splitlines()
                positions = [i for i, line in enumerate(lines) if line == heading]
                if len(positions) != 1:
                    errors.append(f"{name}: section binding changed in {path}; review {heading}")
                    break
                begin = positions[0]
                level = len(heading.split(" ")[0])
                end = next((i for i in range(begin + 1, len(lines))
                            if re.match(r"^#{1," + str(level) + r"} ", lines[i])), len(lines))
                excerpt = "\n".join(lines[begin:end])
            else:
                matches = [p for p in content.split("\n\n") if selection["anchor"] in p]
                if len(matches) != 1:
                    errors.append(f"{name}: excerpt binding changed in {path}; author review required")
                    break
                excerpt = matches[0]
            # Keep operational text. Presentation assets belong to the full guide.
            excerpt = re.sub(r"<video\b[^>]*>.*?</video>", "", excerpt, flags=re.S | re.I)
            excerpt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", excerpt)
            excerpt = re.sub(r"^This video[^\n]*\n?", "", excerpt, flags=re.M)
            excerpt = "\n".join(line.rstrip() for line in excerpt.splitlines())
            excerpt = re.sub(r"\n{3,}", "\n\n", excerpt).strip()
            def relocate(match):
                label, link = match.groups()
                if "://" in link or link.startswith("/"):
                    return match.group(0)
                if link.startswith("#"):
                    # The heading stays in the source guide, not in this excerpt.
                    if not path.startswith("docs/src/"):
                        return match.group(0)
                    source = os.path.relpath(ROOT / path, ROOT / "docs/src/agent-context")
                    return f"[{label}]({source}{link})"
                relative = os.path.relpath(
                    ROOT / path.rsplit("/", 1)[0] / link,
                    ROOT / "docs/src/agent-context",
                )
                return f"[{label}]({relative})"
            excerpt = re.sub(r"\[([^\]]*)\]\(([^)]+)\)", relocate, excerpt)
            excerpts.append(f"Source: {path}\n\n{excerpt}")
        else:
            if "docs/src/api/schema.graphql" in sources:
                schema = sources["docs/src/api/schema.graphql"]
                wanted = release["releases"][topic["version"]]["api"]["schemaSha256"]
                if digest(schema) != wanted:
                    errors.append(f"{name}: released schema hash mismatch; review release sync")
                    continue
                missing = [field for field in topic["contractFields"]
                           if not re.search(rb"^\s+" + field.encode() + rb"\s*[:(]", schema, re.M)]
                if missing:
                    errors.append(f"{name}: missing public contract fields {missing}; review workflow")
                    continue
            metadata = {
                "version": topic["version"],
                "scope": topic["scope"],
                "sources": {p: digest(data) for p, data in sources.items()},
                "topic": topic,
                "generator": digest(Path(__file__).read_bytes()),
            }
            text = json.dumps(metadata, sort_keys=True, indent=2) + "\n\n" + "\n\n".join(excerpts) + "\n"
            target = output / f"{name}.md"
            published[name] = (metadata, excerpts)
            if args.mode in {"check", "promote"}:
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
    if args.mode == "promote":
        destination = ROOT / "docs/src/agent-context"
        destination.mkdir(parents=True, exist_ok=True)
        index = ["# Agent context", "",
                 "Read the reviewed flow for your task. Confirm the installation version before acting.",
                 "These files supply context. Use an authorized interface for installation access.",
                 "Native MCP currently supports read-only inspection.", "",
                 "Maintainers generate candidates and review their diff before promoting them.",
                 "Consumers read these published files directly.", ""]
        catalog = {}
        discovery = ["# Fluxomni operator context", "",
                     "Use the documentation version matching the installation. Edge may include unreleased features.",
                     "Connect and native MCP provide read access. Verify changes through an authorized interface.", "",
                     "- [Start with AI](ai/overview.html)",
                     "- [Copyable prompt](ai/prompt.txt)",
                     "- [All flows](llms-full.txt)",
                     "- [API metadata](api/llms.txt)", ""]
        combined = []
        for name, (metadata, excerpts) in published.items():
            body = (f"# {name}\n\nRelease reference: {metadata['version']}\n\n"
                    f"Scope: {metadata['scope']}\n\n"
                    "[Source hashes and content identity](manifest.json)\n\n"
                    + "## Flow\n\n" + "\n\n".join(excerpts) + "\n")
            (destination / f"{name}.md").write_text(body)
            # Raw text is available to agents without HTML extraction.
            def published_link(match):
                label, link = match.groups()
                if "://" in link or link.startswith("/"):
                    return match.group(0)
                if link.startswith("#"):
                    # The heading stays in the source guide, not in this excerpt.
                    if not path.startswith("docs/src/"):
                        return match.group(0)
                    source = os.path.relpath(ROOT / path, ROOT / "docs/src/agent-context")
                    return f"[{label}]({source}{link})"
                page, separator, anchor = link.partition("#")
                if page.endswith(".md"):
                    page = page[:-3] + ".html"
                return f"[{label}]({page}{separator}{anchor})"
            plain_text = re.sub(r"\[([^\]]*)\]\(([^)]+)\)", published_link, body)
            (destination / f"{name}.txt").write_text(plain_text)
            purpose = metadata["topic"]["guide"]["Purpose"]
            discovery.append(f"- [{purpose}](agent-context/{name}.txt)")
            def root_link(match):
                label, link = match.groups()
                if "://" in link or link.startswith("/"):
                    return match.group(0)
                if link.startswith("#"):
                    # The heading stays in the source guide, not in this excerpt.
                    if not path.startswith("docs/src/"):
                        return match.group(0)
                    source = os.path.relpath(ROOT / path, ROOT / "docs/src/agent-context")
                    return f"[{label}]({source}{link})"
                return f"[{label}]({os.path.normpath('agent-context/' + link)})"
            combined.append(re.sub(r"\[([^\]]*)\]\(([^)]+)\)", root_link, plain_text))
            catalog[name] = {"path": f"{name}.txt", "version": metadata["version"],
                             "scope": metadata["scope"], "sha256": digest(plain_text.encode()),
                             "sources": metadata["sources"]}
            index.append(f"- [{name}]({name}.md) · [plain text]({name}.txt)")
        (destination.parent / "llms.txt").write_text("\n".join(discovery) + "\n")
        (destination.parent / "llms-full.txt").write_text("\n".join(combined))
        (destination / "index.md").write_text("\n".join(index) + "\n")
        (destination / "manifest.json").write_text(json.dumps(catalog, sort_keys=True, indent=2) + "\n")
        (destination / "llms.txt").write_text(
            "# Fluxomni operator context\n\n"
            "Reviewed extracts. Confirm each flow's scope and installation version.\n"
            "Paths are relative to this file.\n\n"
            + "\n".join(f"- [{name}]({name}.txt): {data['scope']}" for name, data in catalog.items())
            + "\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except (ValueError, KeyError, OSError) as exc:
        print(f"Binding rejected: {exc}", file=sys.stderr)
        sys.exit(1)
