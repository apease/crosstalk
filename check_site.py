"""Offline consistency checks for the static CrossTalk site."""
from html.parser import HTMLParser
from pathlib import Path
import json
from urllib.parse import urlsplit
from xml.etree import ElementTree

from refresh_archive import render

BASE = "https://crosstalk.nps.edu/"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.meta = {}
        self.canonical = None
        self.headings = 0
        self.graph = []
        self.is_schema = False
        self.html = path.read_text(encoding="utf8")
        self.feed(self.html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "meta":
            key = attrs.get("name") or attrs.get("property")
            if key:
                self.meta[key] = attrs["content"]
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs["href"]
        if tag == "h1":
            self.headings += 1
        if tag == "script":
            self.is_schema = attrs.get("type") == "application/ld+json"
        for attr in ("href", "src", "srcset"):
            if attr in attrs:
                self.links.append(attrs[attr])

    def handle_data(self, data):
        if self.is_schema:
            self.graph = json.loads(data)["@graph"]

    def handle_endtag(self, tag):
        if tag == "script":
            self.is_schema = False


def check_article(name, page, article):
    meta = page.meta
    assert article["url"] == page.canonical, name
    assert article["headline"] == meta["citation_title"], name
    assert article["datePublished"] == meta["citation_publication_date"].replace("/", "-"), name
    assert article["author"]["name"] in page.html.split("</head>")[1], name
    start, end = article["pageStart"], article["pageEnd"]
    assert (start, end) == (int(meta["citation_firstpage"]), int(meta["citation_lastpage"])), name
    assert f"pp. {start}–{end}" in page.html, name
    bib = Path(name).with_suffix(".bib").read_text(encoding="utf8")
    for value in (article["headline"], meta["citation_author"], f"{start}--{end}", article["isPartOf"]["url"]):
        assert value in bib, (name, value)


def check():
    pages = {p.name: Page(p) for p in Path(".").glob("*.html")}
    sitemap = ElementTree.parse("sitemap.xml").findall(".//{*}loc")
    assert {loc.text for loc in sitemap} == {page.canonical for page in pages.values()}
    assert len({p.meta["description"] for p in pages.values()}) == len(pages)
    for name, page in pages.items():
        url = BASE + ("" if name == "index.html" else name)
        assert page.canonical == page.meta["og:url"] == url, name
        assert page.headings == 1 and page.graph, name
        assert any(node["@id"] == url + "#page" for node in page.graph), name
        for link in page.links:
            target = urlsplit(link)
            if target.scheme:
                continue
            path = target.path or name
            assert Path(path).is_file(), (name, link)
            if target.fragment and path in pages:
                assert target.fragment in pages[path].ids, (name, link)
        for node in page.graph:
            if node["@type"] == "ScholarlyArticle":
                check_article(name, page, node)

    issues = json.loads(Path("issues.json").read_text(encoding="utf8"))["issues"]
    records = {i["url"].split("/handle/")[1]: (str(i["year"]), i["dateLabel"], i["theme"])
               for i in issues}
    assert records and len(records) == len(issues)
    body = pages["issues.html"].html.split("<!-- issues -->")[1].split("<!-- end issues -->")[0]
    assert body.strip() == "\n".join(render(records)).strip()
    print(f"Checked {len(pages)} pages and {len(issues)} issues.")


if __name__ == "__main__":
    check()
