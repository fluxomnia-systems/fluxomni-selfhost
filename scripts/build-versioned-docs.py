#!/usr/bin/env python3
"""Build the Pages site from released self-host tags and the current checkout."""

import argparse
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.compile(r"v\d+\.\d+\.\d+")


def version_key(version):
    return tuple(map(int, version[1:].split(".")))


# Corrections to a published book. The tag stays as released, so take these files
# from one reviewed commit. Do not use main here: it can describe unreleased changes.
CORRECTIONS = {
    "v26.4.2": (
        "203443e1cdd633abd225660ed5b7d4963868c841",
        (
            "README.md",
            "images/user-guide",
            "user-guide/artifacts.md",
            "user-guide/export-import.md",
            "user-guide/obs-desk.md",
            "user-guide/overview.md",
            "user-guide/routes.md",
            "user-guide/rundowns.md",
            "user-guide/settings.md",
            "videos/user-guide/flow-overview.webm",
            "videos/user-guide/playlist-programming.webm",
            "videos/user-guide/rundowns.webm",
            "videos/user-guide/v2642-overview.webm",
        ),
    ),
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def snapshot(ref, dest):
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "archive", ref, "docs"], cwd=ROOT, stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as files:
            files.extractall(dest, filter="data")
    return dest / "docs"


def release_snapshot(version, ref, dest):
    docs = snapshot(ref, dest)
    if version in CORRECTIONS:
        commit, paths = CORRECTIONS[version]
        # Cloudflare Pages builds from a shallow clone, which can miss this commit.
        if subprocess.run(["git", "cat-file", "-e", commit], cwd=ROOT, stderr=subprocess.DEVNULL).returncode:
            subprocess.run(["git", "fetch", "--depth=1", "origin", commit], cwd=ROOT, check=True)
        with tempfile.TemporaryDirectory() as work:
            corrected = snapshot(commit, Path(work))
            for path in paths:
                source, target = corrected / "src" / path, docs / "src" / path
                if source.is_dir():
                    shutil.copytree(source, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(source, target)
    return docs


def stable_changelog(tagged, editorial, version):
    """Use only the matching release entry, preserving the tagged book's history."""
    section = re.compile(
        rf"^(## {re.escape(version)} - [^\n]+)\n.*?(?=^#{{1,2}} |\Z)", re.MULTILINE | re.DOTALL
    )
    original = section.search(tagged)
    if not original:
        return tagged
    matches = list(section.finditer(editorial))
    if len(matches) != 1 or matches[0][1] != original[1]:
        raise ValueError(f"Expected one changelog entry matching {original[1]}")
    return tagged[:original.start()] + matches[0][0] + tagged[original.end():]


def build(source, output, url, ref):
    env = dict(os.environ, MDBOOK_OUTPUT__HTML__SITE_URL=url)
    if ref:
        # Readers of a release should see its source. Editing happens on main.
        env["MDBOOK_OUTPUT__HTML__EDIT_URL_TEMPLATE"] = (
            f"https://github.com/fluxomnia-systems/fluxomni-selfhost/blob/{ref}/docs/{{path}}"
        )
    subprocess.run(["mdbook", "build", str(source), "-d", str(output)], env=env, check=True)


def add_navigation(site, books, latest, catalog):
    # Index each book before walking it so the root book cannot absorb nested versions.
    pages = {
        slug: {
            path.relative_to(site / slug): path
            for path in (site / slug).rglob("*.html")
            if slug or path.relative_to(site).parts[0] not in books
        }
        for slug in books
    }
    for slug, chapters in pages.items():
        for chapter, page in chapters.items():
            html = page.read_text(encoding="utf-8")
            if not slug and latest == catalog["latestStable"] and chapter.as_posix() == "changelog.html":
                html = html.replace(f'/blob/{latest}/docs/src/changelog.md" title="Suggest an edit"',
                                    '/blob/main/docs/src/changelog.md" title="Suggest an edit"')
            if slug == "edge":
                html = html.replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1)
            if "<main>" not in html:  # mdBook's generated redirect pages
                if slug == "edge":
                    page.write_text(html, encoding="utf-8")
                continue
            links = []
            for target, label in books.items():
                if target == slug:
                    links.append(f'<strong aria-current="true">{escape(label)}</strong>')
                else:
                    destination = pages[target].get(chapter, site / target / "index.html")
                    href = escape(os.path.relpath(destination, page.parent), quote=True)
                    links.append(f'<a href="{href}">{escape(label)}</a>')
            note = (
                "Edge follows development. Features and commands can change before release."
                if slug == "edge"
                else f"These docs describe {slug or latest}."
            )
            if chapter.as_posix() == "getting-started/quick-start.html":
                version = slug or latest
                note += f" To install the version shown here, set <code>FLUXOMNI_VERSION={version}</code> on the installer command."
                if slug != "edge" and "archivedCoreReleases" in catalog:
                    note += (" The Core records v26.1.0, v26.2.0–v26.2.4 and v26.3.1 in historical catalogs"
                             " have no Self-Host installers. See <code>/edge/release-manifest.json</code> for current availability.")
            nav = (
                '<nav aria-label="Documentation version" style="margin: 1em 0">'
                'Docs version: ' + ' · '.join(links) + f'<p>{note}</p></nav>'
            )
            page.write_text(html.replace("<main>", "<main>\n" + nav, 1), encoding="utf-8")


# The app links to these names. Only the book paths change when chapters move.
GUIDES = {
    "routes": "user-guide/routes",
    "fleet": "user-guide/fleet",
    "attention": "user-guide/attention",
    "artifacts": "user-guide/artifacts",
    "settings": "user-guide/settings",
    "rundowns": "user-guide/rundowns",
    "updates": "getting-started/quick-start#auto-updates",
}


# Fluxomni clients depend on these paths. Only add entries to this list.
# Keep it separate from GUIDES and the release manifest so deletions fail the build.
PUBLISHED_GUIDES = {
    "": ("routes", "fleet", "attention", "artifacts", "settings", "updates", "rundowns"),
    "v26.3.2": ("routes", "fleet", "attention", "artifacts", "settings", "updates"),
    "v26.4.0": ("routes", "fleet", "attention", "artifacts", "settings", "updates", "rundowns"),
    "v26.4.1": ("routes", "fleet", "attention", "artifacts", "settings", "updates", "rundowns"),
}


def write_redirects(site, versions, base):
    rules = []
    for topic, target in GUIDES.items():
        chapter, _, anchor = target.partition("#")
        for version in ["", *versions]:
            page = site / version / (chapter + ".html")
            if not page.is_file() or (anchor and f'id="{anchor}"' not in page.read_text()):
                if version == "v26.3.2" and topic == "rundowns":
                    continue
                raise ValueError(f"Missing guide for {topic} in {version or 'stable'}: {target}")
            suffix = f"/{version}" if version else ""
            prefix = f"{version}/" if version else ""
            rules.append(f"{base}go/{topic}{suffix} {base}{prefix}{target} 302")
    required = {
        f"{base}go/{topic}" + (f"/{version}" if version else "")
        for version, topics in PUBLISHED_GUIDES.items()
        for topic in topics
    }
    missing = required - {rule.split()[0] for rule in rules}
    if missing:
        raise ValueError(f"Missing permanent guide URLs: {sorted(missing)}")
    (site / "_redirects").write_text("\n".join(rules) + "\n", encoding="utf-8")


def write_discovery(site, base):
    # Run before building the tagged and edge books. Only list stable chapters.
    root = "https://docs.fluxomni.io" + base
    urls = []
    for page in sorted(site.rglob("*.html")):
        if page.name in {"404.html", "print.html", "toc.html"}:
            continue
        if "<main>" not in page.read_text(encoding="utf-8"):
            continue
        path = page.relative_to(site).as_posix()
        path = path.removesuffix("index.html") if page.name == "index.html" else path[:-5]
        urls.append(f"<url><loc>{root}{quote(path)}</loc></url>")
    sitemap = ['<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', *urls, "</urlset>"]
    (site / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    (site / "robots.txt").write_text(f"Sitemap: {root}sitemap.xml\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-path", default="/", help="Pages URL path, e.g. /project/")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        parser.error("--output must be a new or empty directory")
    base = "/" + args.base_path.strip("/") + "/" if args.base_path.strip("/") else "/"

    manifest = json.loads((ROOT / "docs/src/release-manifest.json").read_text())
    latest = manifest["latestStable"]
    tags = set(git("tag", "--list").splitlines())
    refs = {}
    for version, release in manifest["releases"].items():
        ref = release["selfhostRef"]
        if VERSION.fullmatch(version) and VERSION.fullmatch(ref) and ref in tags:
            if git("ls-tree", ref, "--", "docs/book.toml", "docs/src/SUMMARY.md").count("\n") == 2:
                refs[version] = ref
    versions = sorted(refs, key=version_key, reverse=True)
    if latest not in refs:
        # Release sync can merge before the matching self-host tag is published.
        previous = next((v for v in versions if version_key(v) < version_key(latest)), None)
        if previous is None:
            parser.error(f"no tagged docs snapshot for {latest} or an earlier release; fetch tags")
        print(f"{latest} has no tagged docs snapshot yet; keeping {previous} at the root.", file=sys.stderr)
        latest = previous
    books = {"": f"Latest stable ({latest})", "edge": "Edge", **{v: v for v in versions}}
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        site = work / "site"
        stable = release_snapshot(latest, refs[latest], work / "root")
        changelog = stable / "src/changelog.md"
        if latest == manifest["latestStable"] and changelog.exists():
            editorial = (ROOT / "docs/src/changelog.md").read_text(encoding="utf-8")
            changelog.write_text(stable_changelog(changelog.read_text(encoding="utf-8"), editorial, latest),
                                 encoding="utf-8")
        build(stable, site, base, refs[latest])
        write_discovery(site, base)
        for version in versions:
            source = release_snapshot(version, refs[version], work / version)
            build(source, site / version, base + version + "/", refs[version])
        build(ROOT / "docs", site / "edge", base + "edge/", None)
        add_navigation(site, books, latest, manifest)
        write_redirects(site, versions, base)
        shutil.copytree(site, output, dirs_exist_ok=True)


if __name__ == "__main__":
    main()
