"""Compare the preview to a separately built mdBook tree. Never write to the baseline."""
from html.parser import HTMLParser
from pathlib import Path


class Article(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.article = False
        self.ids = set()
        self.urls = set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.article = True
        if not self.article:
            return
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in {"source", "img", "video"} and "src" in attrs:
            self.urls.add(attrs["src"])

    def handle_endtag(self, tag):
        if tag == "main":
            self.article = False


book = Path("book")
preview = Path("dist")
files = [p.relative_to(book) for p in book.rglob("*") if p.is_file()]
changed = 0
for path in files:
    src, dst = book / path, preview / path
    if not dst.is_file():
        raise ValueError(f"Removed {path}")
    if src.read_bytes() == dst.read_bytes():
        continue
    if path.suffix != ".html":
        raise ValueError(f"Changed original asset or rule file {path}")
    old, new = Article(src), Article(dst)
    missing = (old.ids - new.ids) | (old.urls - new.urls)
    if missing:
        raise ValueError(f"{path} lost {missing}")
    changed += 1
if changed != 6:
    raise ValueError(f"Expected six preview pages, found {changed}")
print(f"Verified {len(files)} paths including {changed} Starlight pages")
