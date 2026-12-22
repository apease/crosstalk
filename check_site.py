"""Offline consistency checks for the static CrossTalk site."""
from html.parser import HTMLParser
from pathlib import Path
import json
import posixpath
from html import escape
from urllib.parse import unquote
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
    for style in ("APA", "IEEE", "Chicago"):
        assert f'data-style="{style}"' in page.html, name
    downloads = [unquote(url.split(",", 1)[1]) for url in page.links if url.startswith("data:")]
    assert any("TY  - JOUR" in data and "TI  - " + article["headline"] in data for data in downloads), name
    if name.startswith("articles/"):
        for author in article.get("author", []):
            assert escape(author["name"]) in page.html.split("</head>")[1], name
        start = article["pageStart"]
        assert start == int(meta["citation_firstpage"]), name
        loc = f"p. {start}"
        if "pageEnd" in article:
            assert int(meta["citation_lastpage"]) == article["pageEnd"] >= start, name
            loc = f'pp. {start}–{article["pageEnd"]}'
        assert loc in page.html, name
        assert any("@article{" in data and "pages = {" + str(start) in data for data in downloads), name
        return
    assert article["author"]["name"] in page.html.split("</head>")[1], name
    start, end = article["pageStart"], article["pageEnd"]
    assert (start, end) == (int(meta["citation_firstpage"]), int(meta["citation_lastpage"])), name
    assert f"pp. {start}–{end}" in page.html, name
    bib = Path(name).with_suffix(".bib").read_text(encoding="utf8")
    for value in (article["headline"], meta["citation_author"], f"{start}--{end}", article["isPartOf"]["url"]):
        assert value in bib, (name, value)


def check():
    pages = {p.as_posix(): Page(p) for p in Path(".").rglob("*.html")}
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
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), target.path)) if target.path else name
            assert path in pages or Path(path).is_file(), (name, link)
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
    from build_library import prepare
    archive, articles = prepare()
    assert len({a["path"] for a in articles}) == len(articles)
    for issue in archive:
        assert issue["articles"], issue["key"]
        if "original" in issue:
            assert [a["source"] for a in issue["articles"]] == [
                a["code"] for a in issue["original"]["articles"]], issue["key"]
            for a in issue["articles"]:
                assert issue["pdfurl"] + "#page=" + str(a["pdf"]) in pages[issue["path"]].links
        starts = [a["start"] for a in issue["articles"]]
        assert min(starts) >= 1 and starts == sorted(starts), issue["key"]
        for a in issue["articles"]:
            assert "../" + a["path"] in pages[issue["path"]].links, issue["key"]
    for a in articles:
        path, issue = a["path"], a["issue"]
        assert path in pages["research.html"].links, path
        assert "../" + path in pages[issue["path"]].links, path
        if a["pdf"] is None:
            assert a.get("id") and a["contentsPage"] >= 1, path
            assert "Contents listing only" in pages[path].html, path
            assert "Download issue PDF" not in pages[path].html, path
        if not a["authors"]:
            assert "citation_author" not in pages[path].meta, path
            assert "No byline indexed" in pages[path].html, path
        target = a["pdf"] or a["contentsPage"]
        assert target > 0 and issue["pdfurl"] + "#page=" + str(target) in pages[path].links, path
        for slug in a["topics"]:
            assert "../" + path in pages[f"topics/{slug}.html"].links, path
    print(f"Checked {len(pages)} pages, {len(articles)} articles and {len(issues)} issues.")


if __name__ == "__main__":
    check()
