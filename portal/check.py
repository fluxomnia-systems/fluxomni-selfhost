"""Check the portal against the independent mdBook build before publishing."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


class Article(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.article = False
        self.ids = set()
        self.media = set()
        self.links = set()
        self.searchable = False
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-pagefind-body" in attrs:
            self.searchable = True
        if tag == "main":
            self.article = True
        if self.article and "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in {"source", "img", "video"} and "src" in attrs and self.article:
            self.media.add(attrs["src"])
        for attr in ("href", "src", "poster"):
            if attrs.get(attr):
                self.links.add(attrs[attr])
        if tag == "option" and self.article and attrs.get("value"):
            self.links.add(attrs["value"])

    def handle_endtag(self, tag):
        if tag == "main":
            self.article = False


book = Path("book")
portal = Path("dist")
files = [p.relative_to(book) for p in book.rglob("*") if p.is_file()]
chapters = {}
for path in files:
    src, dst = book / path, portal / path
    if not dst.is_file():
        raise ValueError(f"Removed {path}")
    if (path.suffix != ".html" or path.name in {"404.html", "print.html", "toc.html"}
            or "<main>" not in src.read_text()):
        if src.read_bytes() != dst.read_bytes():
            raise ValueError(f"Changed original file {path}")
        continue
    old, new = Article(src), Article(dst)
    if not new.searchable:
        raise ValueError(f"Not searchable: {path}")
    missing = (old.ids - new.ids) | (old.media - new.media)
    if missing:
        raise ValueError(f"{path} lost {missing}")
    chapters[path] = new

for path, article in chapters.items():
    for link in article.links:
        url = urlsplit(urljoin("/" + path.as_posix(), link))
        if url.scheme or url.netloc:
            continue
        target = Path(unquote(url.path).lstrip("/"))
        if (portal / target).is_dir():
            target /= "index.html"
        elif not (portal / target).is_file():
            target = Path(f"{target}.html")
        if not (portal / target).is_file():
            raise ValueError(f"Missing destination from {path}: {link}")
        if target in chapters and url.fragment and unquote(url.fragment) not in chapters[target].ids:
            raise ValueError(f"Missing anchor from {path}: {link}")

index = json.loads((portal / "pagefind/pagefind-entry.json").read_text())
count = sum(lang["page_count"] for lang in index["languages"].values())
if not chapters or count != len(chapters):
    raise ValueError(f"Indexed {count} of {len(chapters)} chapters")
print(f"Verified {len(files)} paths and {count} searchable chapters")
