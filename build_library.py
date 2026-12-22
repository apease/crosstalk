"""Build the static journal from locally reviewed metadata. No network access."""
import calendar
import json
import re
from collections import defaultdict
from html import escape as esc
from pathlib import Path
from urllib.parse import quote

from refresh_archive import render

BASE = "https://crosstalk.nps.edu/"
JOURNAL = "CrossTalk: The Journal of Defense Software Engineering"
FEATURED = {"75130-32": "pipeline-performance", "75131-25": "software-supply-chain",
            "75134-14": "software-testing"}
# Prefer title matches. Only repeated terms from the article opening are used
# for additional subject assignments.
TOPICS = {
    "ai": ("Artificial intelligence & machine learning", "Intelligent systems, neural networks and data-driven methods.", r"artificial intelligence|machine learning|machine intelligence|reinforcement learning|knowledge.based systems?|deep learning|neural network|expert systems?|intelligent systems?|AI|ML|data science|genetic algorithms?"),
    "cybersecurity": ("Cybersecurity", "Software assurance, supply chain risk and information protection.", r"cyber\w*|secur\w*|attack\w*|information assurance|software assurance|vulnerab\w*|cryptograph\w*|survivability"),
    "devsecops": ("DevSecOps & Agile", "Agile teams, delivery pipelines and continuous integration.", r"devops|devsecops|agile|scrum|continuous (?:development|delivery|integration)|pipeline\w*|extreme programming"),
    "testing": ("Software testing", "Test design, verification, validation and defect detection.", r"test\w*|verification|validation|defects?|IV&V|inspection\w*|debugging"),
    "systems": ("Model-based systems engineering", "Modeling methods, simulation and systems integration.", r"model.based|model.driven|MBSE|systems? engineering|modeling|modelling|UML|simulation\w*|sysml"),
    "acquisition": ("Defense acquisition", "Contracts, procurement and delivery of defense systems.", r"acquisition\w*|procur\w*|contracts?|contracting|COTS|outsourcing|source selection"),
    "architecture": ("Software architecture", "System design, reuse, product lines and interoperability.", r"architect\w*|reuse|reusability|interoperability|product lines?|design patterns?|component.based|software design|open systems?"),
    "management": ("Engineering management", "Project planning, risk, cost and the software workforce.", r"manag\w*|leadership|teams?|estim\w*|costs?|planning|schedule\w*|risk\w*|workforce|training|education|professional\w*|organizations?"),
    "quality": ("Quality & measurement", "Software metrics, process improvement and reliability.", r"metrics?|measur\w*|quality|reliability|process improvement|maturity|CMMI?|TSP|PSP|six sigma|productivity|safety"),
    "engineering": ("Software engineering practice", "Programming, software maintenance and field experience.", r"programming|maintenance|development|languages?|configuration|requirements|ada|java|legacy|reengineering|standards?|sustainment"),
}


def read(path):
    return Path(path).read_text(encoding="utf8")


def write(path, content):
    file = Path(path)
    file.parent.mkdir(exist_ok=True)
    file.write_text("\n".join(line.rstrip() for line in content.rstrip().split("\n")) + "\n", encoding="utf8", newline="\n")


def replace_block(path, marker, body):
    before, after = read(path).split(f"<!-- {marker} -->")
    indent = before.split("\n")[-1]
    after = after.split(f"<!-- end {marker} -->")[1]
    write(path, f"{before}<!-- {marker} -->\n{body}\n{indent}<!-- end {marker} -->{after}")


def subjects(article):
    matches = []
    for text in [article["title"], ", ".join(article.get("keywords", []))]:
        for slug, (_, _, pattern) in TOPICS.items():
            if slug not in matches and re.search(r"\b(?:" + pattern + r")\b", text, re.I):
                matches.append(slug)
    return matches[:3] or ["engineering"]


def prepare():
    catalog = json.loads(read("catalog.json"))
    issues, articles = [], []
    for issue in json.loads(read("issues.json"))["issues"]:
        key = issue["url"].split("/")[-1]
        issue.update(catalog.get(key, {"articles": []}))
        issue.update(key=key, path=f"issues/{key}.html",
                     date=issue["dateLabel"].replace("-", "–"), theme=issue["theme"] or "")
        if "file" in issue:
            issue["pdfurl"] = f'https://calhoun.nps.edu/server/api/core/bitstreams/{issue["file"]}/content'
        month = issue["date"].split("–")[0].split()[0]
        iso = str(issue["year"])
        if month in calendar.month_name:
            iso += f"-{list(calendar.month_name).index(month):02}"
        issue["iso"] = iso
        issues.append(issue)
        if "duplicateOf" in issue:
            continue
        for a in issue["articles"]:
            # A scan can contain several items on one page, or only a contents entry.
            code = f'{key}-{a.get("id", a["pdf"])}'
            path = FEATURED.get(code, f"articles/{code}") + ".html"
            a.update(code=code, path=path, topics=subjects(a), issue=issue)
            words = re.findall(r"[\w]+", a["title"].lower())
            a["terms"] = {w for w in words if len(w) > 3} - {
                "software", "using", "engineering", "with", "from", "that", "what", "into"}
            articles.append(a)
    # An archival duplicate is another way to read the same articles.
    by_key = {i["key"]: i for i in issues}
    for i in issues:
        if "duplicateOf" in i:
            original = by_key[i["duplicateOf"]]
            originals = {a["code"]: a for a in original["articles"]}
            for record in i["articles"]:
                source = originals[record["source"]]
                record.update(path=source["path"], issue=i, title=source["title"],
                              authors=source["authors"], start=source["start"])
            i["original"] = original
    return issues, articles


def page(path, title, description, section, content, nodes=(), meta="", script=""):
    root = "../" if "/" in path else ""
    url = BASE + path
    template = read("index.html")
    header = template[template.index("<body"):template.index("  <main")]
    footer = template[template.index("  <footer>"):]
    header = header.replace(' aria-current="page"', "").replace(
        f'href="{section}.html"', f'href="{section}.html" aria-current="page"')
    if root:
        def relative(html):
            return re.sub(r'((?:href|src)=")(?!mailto:|https?:|#)', r'\1../', html)
        header, footer = relative(header), relative(footer)
    graph = [{"@type": "WebPage", "@id": url + "#page", "url": url,
              "name": title, "description": description}, *nodes]
    schema = json.dumps({"@context": "https://schema.org", "@graph": graph},
                        ensure_ascii=False).replace("<", "\\u003c")
    scripts = f'<script defer src="{root}{script}.js"></script>' if script else ""
    write(path, f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} | CrossTalk</title>
  <meta name="description" content="{esc(description)}">
  <meta name="theme-color" content="#102a4b">
  <meta property="og:site_name" content="CrossTalk">
  <meta property="og:type" content="{'article' if meta else 'website'}">
  <meta property="og:title" content="{esc(title)} | CrossTalk">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{BASE}CrossTalkLogo.png">
  <meta name="twitter:card" content="summary_large_image">
  {meta}
  <link rel="canonical" href="{url}">
  <link rel="icon" type="image/svg+xml" href="{root}favicon.svg">
  <link rel="stylesheet" href="{root}styles.css">
  <script type="application/ld+json">{schema}</script>
  {scripts}
</head>
{header}  <main id="main">
    {content}
  </main>
{footer}""")


def volume(i):
    return " · ".join(label + str(i[k]) for k, label in
                      [("volume", "Vol. "), ("number", "No. ")] if k in i)


def pages(a):
    return f'pp. {a["start"]}–{a["end"]}' if "end" in a else f'p. {a["start"]}'


def organization(name):
    return name.startswith(("Defense ", "Defense-", "Software Technology", "Office of the ", "Ada Resource")) or name in {
        "DISA", "Staff", "AdaIC Staff"
    }


def byline(a):
    if not a["authors"]:
        return "No byline indexed"
    return join_names(a["authors"], "and") + (" et al." if a.get("etAl") else "")


def name_forms(name):
    """Return display forms for the citation styles and reference managers."""
    if organization(name) or " " not in name:
        return name, name, name, "{" + name + "}"
    parts = name.split()
    suffix = parts.pop() if parts[-1] in ("Jr", "Jr.", "Sr.", "II", "III", "IV") else ""
    last = parts.pop()
    while parts and parts[-1].lower() in ("de", "der", "van", "von", "la", "del"):
        last = parts.pop() + " " + last
    initials = " ".join("-".join(s[0] + "." for s in p.split("-") if s) for p in parts)
    tail = ", " + suffix if suffix else ""
    full = last + ", " + " ".join(parts) + tail
    return (full, last + ", " + initials + tail,
            initials + " " + last + tail, last + tail + ", " + " ".join(parts))


def join_names(names, conjunction):
    if len(names) < 3:
        return f" {conjunction} ".join(names)
    return ", ".join(names[:-1]) + f", {conjunction} " + names[-1]


def citation(a):
    i = a["issue"]
    full = apa = ieee = bibnames = ()
    chicago = []
    if a["authors"]:
        full, apa, ieee, bibnames = zip(*(name_forms(author) for author in a["authors"]))
        chicago = [full[0], *a["authors"][1:]]
    title, date, year = a["title"], i["date"], i["year"]
    vol, num = i.get("volume"), i.get("number")
    loc = pages(a)
    url = i["url"]
    period = "" if title.endswith((".", "?", "!")) else "."
    apa_vol = (f", {vol}" if vol else "") + (f"({num})" if num and vol else f", no. {num}" if num else "")
    ie_vol = (f"vol. {vol}, " if vol else "") + (f"no. {num}, " if num else "")
    ch_vol = (f" {vol}" if vol else "") + (f", no. {num}" if num else "")
    span = loc.split(" ", 1)[1]
    # A single recorded start is a locator, not an inferred one-page range.
    citations = {
        "APA": f"{join_names(apa, '&')} ({year}). {title}{period} {JOURNAL}{apa_vol}, {span}. {url}",
        "IEEE": f"{join_names(ieee, 'and')}, “{title},” {JOURNAL}, {ie_vol}{loc}, {date}. [Online]. Available: {url}",
        "Chicago": f"{join_names(chicago, 'and')}. “{title}{period}” {JOURNAL}{ch_vol} ({date}): {span}. {url}",
    }
    if not full:
        citations = {
            "APA": f"{title}{period} ({year}). {JOURNAL}{apa_vol}, {span}. {url}",
            "IEEE": f"“{title},” {JOURNAL}, {ie_vol}{loc}, {date}. [Online]. Available: {url}",
            "Chicago": f"“{title}{period}” {JOURNAL}{ch_vol} ({date}): {span}. {url}",
        }
    elif a.get("etAl"):
        for style, name in zip(citations, (apa[0], ieee[0], full[0])):
            citations[style] = citations[style].replace(name, name + " et al.", 1).replace("et al..", "et al.")
        bibnames = (*bibnames, "others")
    fields = {"author": " and ".join(bibnames), "title": "{" + title + "}", "journal": JOURNAL,
              "year": year, "volume": vol, "number": num, "pages": span.replace("–", "--"), "url": url}
    bib = "@article{CrossTalk" + a["code"] + ",\n"
    for field, value in fields.items():
        if value:
            value = re.sub(r"([&%_#$])", r"\\\1", str(value))
            bib += f"  {field} = {{{value}}},\n"
    bib += "}\n"
    ris = [("TY", "JOUR"), ("TI", title), *(("AU", author) for author in full), ("JO", JOURNAL),
           ("PY", year), ("DA", i["iso"].replace("-", "/")), ("VL", vol), ("IS", num),
           ("SP", a["start"]), ("EP", a.get("end")), ("UR", url)]
    if a.get("etAl"):
        ris.append(("N1", "Additional authors are credited as et al. in the source."))
    ris = "".join(f"{k}  - {v}\r\n" for k, v in ris if v) + "ER  - \r\n"
    downloads = ""
    for ext, data, label in [("bib", bib, "BibTeX"), ("ris", ris, "RIS")]:
        href = "data:text/plain;charset=utf-8," + quote(data)
        if ext == "bib" and a["code"] in FEATURED:
            href = FEATURED[a["code"]] + ".bib"
            write(href, bib)
        downloads += f'<a download="CrossTalk-{a["code"]}.{ext}" href="{href}">{label} ↓</a>'
    formats = "\n".join(f'<p data-style="{style}"><strong>{style}</strong> <span>{esc(text)}</span></p>'
                        for style, text in citations.items())
    note = "" if "end" in a else '<p class="locator">Only the starting page is indexed. Check the PDF for the full range.</p>'
    if a["pdf"] is None:
        note = '<p class="locator">The starting page comes from the printed contents list.</p>'
    return f"""<section id="citation">
        <h2>Cite this article</h2>
        <div class="formats" hidden></div>
        {formats}
        {note}
        <div class="exports"><button class="button primary" hidden>Copy citation</button>{downloads}<span role="status"></span></div>
      </section>"""


def article_tools(a, related, root):
    tags = "".join(f'<a href="{root}topics/{slug}.html">{esc(TOPICS[slug][0])}</a>' for slug in a["topics"])
    links = "".join(f'<li><a href="{root}{b["path"]}">{esc(b["title"])}</a> · {b["issue"]["year"]}</li>'
                    for b in related)
    return f"""<div class="tags">{tags}</div>
      {citation(a)}
      <section class="related"><h2>Related research</h2><ul>{links}</ul></section>"""


def article_page(a, groups):
    i = a["issue"]
    candidates = {b["code"]: b for slug in a["topics"] for b in groups[slug] if b != a}

    def rank(b):
        return len(a["terms"] & b["terms"]) * 3 + len(set(b["topics"]) & set(a["topics"]))

    related = sorted(candidates.values(), key=rank, reverse=True)[:3]
    if a["code"] in FEATURED:
        replace_block(a["path"], "tools", article_tools(a, related, ""))
        return
    url = BASE + a["path"]
    node = {"@type": "ScholarlyArticle", "@id": url + "#article", "url": url, "headline": a["title"],
            "datePublished": i["iso"], "pageStart": a["start"],
            "author": [{"@type": "Organization" if organization(name) else "Person", "name": name} for name in a["authors"]],
            "isPartOf": {"@type": "PublicationIssue", "url": BASE + i["path"], "name": i["date"]},
            "keywords": [TOPICS[t][0] for t in a["topics"]] + a.get("keywords", [])}
    properties = [("title", a["title"]), *(("author", name_forms(n)[0]) for n in a["authors"]),
                  ("journal_title", JOURNAL), ("issn", "2160-1593"), ("firstpage", a["start"]),
                  ("publication_date", i["iso"].replace("-", "/")),
                  ("volume", i.get("volume")), ("issue", i.get("number"))]
    if "end" in a:
        node["pageEnd"] = a["end"]
        properties.append(("lastpage", a["end"]))
    meta = "\n  ".join(f'<meta name="citation_{k}" content="{esc(str(v))}">' for k, v in properties if v)
    if not a["authors"]:
        del node["author"]
    credit = " by " + byline(a) if a["authors"] else ""
    description = f'{a["title"]}{credit}. CrossTalk, {i["date"]}, {pages(a)}. Read the issue and export a citation.'
    summary = ""
    if a.get("summary"):
        summary = f'<h2>Research summary</h2><p>{esc(a["summary"])}</p>'
        node["description"] = a["summary"]
    details = " · ".join(filter(None, (i["date"], volume(i), pages(a))))
    if a["pdf"] is None:
        description = description.replace("Read the issue and export a citation.", "Contents listing and citation only.")
        target = a["contentsPage"]
        read_heading = "Contents listing only"
        location = (f'The contents list this article on printed page {a["start"]}. '
                    'Its opening page is missing from the NPS scan.')
        action = "View contents in PDF ↓"
    else:
        target = a["pdf"]
        read_heading = "Read the article"
        location = f'Starts on printed page {a["start"]}, page {target} in the NPS issue PDF.'
        action = "Download issue PDF ↓"
    body = f"""<article class="wrap section paper">
      <p class="trail"><a href="../issues.html">Issue archive</a> / <a href="../{i['path']}">{i['date']}</a></p>
      <div class="guide">
        <div>
          <p class="eyebrow">CrossTalk</p>
          <h1>{esc(a['title'])}</h1>
          <p class="byline">{esc(byline(a))}</p>
          <p>{details}</p>
          {summary}
        </div>
        <aside>
          <h2>{read_heading}</h2>
          <p>{location}</p>
          <a class="button primary" href="{i['pdfurl']}#page={target}">{action}</a>
          <a href="../{i['path']}">Explore this issue →</a>
        </aside>
      </div>
      {article_tools(a, related, "../")}
    </article>"""
    page(a["path"], a["title"], description, "research", body, [node], meta, "cite")


def preview(i, root):
    if not Path(f'covers/{i["key"]}.jpg').is_file():
        return ""
    return f'<img class="cover" src="{root}covers/{i["key"]}.jpg" alt="First available journal page, {i["date"]}" width="356" height="460">'


def listing(a, root, in_issue=False, searchable=False):
    i = a["issue"]
    attrs = ""
    if searchable:
        search = " ".join(a.get("keywords", []) + [a.get("summary", "")] +
                          [TOPICS[t][0] for t in a["topics"]])
        attrs = f' data-year="{i["year"]}" data-topics="{" ".join(a["topics"])}" data-terms="{esc(search)}"'
    label = pages(a) if in_issue else f'{i["date"]} · {pages(a)}'
    if "source" in a:
        target = f'{i["pdfurl"]}#page={a["pdf"]}'
        label += f' · <a class="scan" href="{target}">PDF p. {a["pdf"]} ↓</a>'
    if a["pdf"] is None:
        label += " · Contents only"
    return (f'<li{attrs}><div><a href="{root}{a["path"]}">{esc(a["title"])}</a>'
            f'<span>{esc(byline(a))}</span></div><small>{label}</small></li>')


def issue_page(i, newer, older):
    def neighbor(other, label):
        return f'<a href="../{other["path"]}">{label} · {other["date"]}</a>' if other else ""
    articles = i["articles"]
    title = i["theme"] or i["date"]
    label = " · ".join(filter(None, ("CrossTalk", i["date"] if i["theme"] else "", volume(i))))
    description = f'CrossTalk, {i["date"]}. {i["theme"]} Browse the issue and read the original publication at NPS.'
    pdf = f'<a class="button primary" href="{i["pdfurl"]}">Download issue PDF ↓</a>' if "pdfurl" in i else ""
    warning = esc(i.get("note", "For all articles and departments, see the original issue."))
    if "original" in i:
        description = f'CrossTalk, {i["date"]}. {warning}'
        source = i["original"]
        warning += f' See the <a href="../{source["path"]}">{source["date"]} issue</a> for citations.'
    if i.get("coverOnly"):
        pdf = pdf.replace("Download issue PDF", "Download cover PDF")
        description = f'CrossTalk, {i["date"]}. {warning}'
    if articles:
        rows = "\n".join(listing(a, "../", True) for a in articles)
        contents = f'<h2>Indexed articles</h2><p>{warning}</p><ul class="records">{rows}</ul>'
    else:
        contents = '<p class="note">This issue has not been indexed by article yet. Browse the original issue for its full contents.</p>'
    body = f"""<section class="wrap section inner">
      <p class="trail"><a href="../issues.html">Issue archive</a> / {i['date']}</p>
      <div class="spotlight">
        {preview(i, "../")}
        <div><p class="eyebrow">{label}</p><h1>{esc(title)}</h1>
          <div class="quick-links">{pdf}<a href="{i['url']}">NPS record ↗</a></div>
        </div>
      </div>
      {contents}
      <div class="neighbors">{neighbor(older, '← Older')}{neighbor(newer, 'Newer →')}</div>
    </section>"""
    node = {"@type": "PublicationIssue", "@id": BASE + i["path"] + "#issue", "name": title,
            "datePublished": i["iso"], "sameAs": i["url"], "isPartOf": {"@type": "Periodical", "name": JOURNAL},
            "hasPart": [{"@type": "Article", "url": BASE + a["path"], "name": a["title"]} for a in articles]}
    if "number" in i:
        node["issueNumber"] = i["number"]
    page(i["path"], i["date"] + (" · " + title if i["theme"] else ""), description, "issues", body, [node])


def collections(issues, articles, groups):
    tiles, options = [], []
    for slug, (name, description, _) in TOPICS.items():
        selected = groups[slug]
        path = f"topics/{slug}.html"
        tiles.append(f'<li><a href="{path}">{esc(name)} <small>{len(selected)} →</small></a></li>')
        options.append(f'<option value="{slug}">{esc(name)}</option>')
        rows = "\n".join(listing(a, "../") for a in selected)
        body = f"""<section class="wrap section inner">
      <p class="trail"><a href="../topics.html">Topics</a> / CrossTalk</p>
      <h1>{esc(name)}</h1><p>{esc(description)}</p>
      <div class="section-heading"><strong>{len(selected)} articles</strong>
        <a class="more" href="../research.html?topic={slug}">Search within this topic →</a></div>
      <ul class="records">{rows}</ul>
    </section>"""
        page(path, name, f"{name} in CrossTalk. {description}", "topics", body)
    tiles = '<ul class="subjects">' + "\n".join(tiles) + "</ul>"
    page("topics.html", "Research topics", "Explore CrossTalk research collections by software engineering subject.",
         "topics", f'<section class="wrap section inner"><p class="eyebrow">CrossTalk</p><h1>Research topics</h1>{tiles}</section>')
    i = issues[0]
    replace_block("index.html", "highlights", f"""    <section class="wrap section highlights">
      <div class="spotlight">
        <a href="{i['path']}">{preview(i, "")}</a>
        <div><p class="eyebrow">Latest archived issue · {i["date"]}</p>
          <h2><a href="{i['path']}">{esc(i['theme'] or i['date'])}</a></h2>
          <a class="more" href="{i['path']}">Explore the issue →</a>
        </div>
      </div>
      <h2>Browse by topic</h2>
      {tiles}
    </section>""")
    years = "".join(f'<option>{year}</option>' for year in sorted({i["year"] for i in issues}, reverse=True))
    rows = []
    for i in issues:
        if "original" not in i:
            rows.extend(listing(a, "", searchable=True) for a in i["articles"])
        rows.append(f'<li data-year="{i["year"]}" data-issue><div><a href="{i["path"]}">'
                    f'CrossTalk · {i["date"]}</a><span>{esc(i["theme"])}</span></div><small>Full issue</small></li>')
    results = "\n".join(rows)
    body = f"""<section class="wrap section inner">
      <p class="eyebrow">CrossTalk</p>
      <h1>Search the journal</h1>
      <p>{len(articles):,} indexed articles and {len(issues)} issues. The index includes historical newsletters. Some articles are listed only in the printed contents.</p>
      <form id="filters" role="search" hidden>
        <div class="finder"><input aria-label="Search by title, author or keyword" type="search" name="q" placeholder="Title, author or keyword"><button class="button primary">Search</button></div>
        <div class="quick-links">
          <label>Topic <select name="topic"><option value="">All topics</option>{"".join(options)}</select></label>
          <label>Year <select name="year"><option value="">All years</option>{years}</select></label>
          <label>Show <select name="kind"><option value="">All results</option><option value="article">Articles</option><option value="issue">Issues</option></select></label>
          <button type="reset">Clear filters</button>
        </div>
      </form>
      <p id="count" role="status" tabindex="-1"></p>
      <ul class="records" id="results">{results}</ul>
      <button id="more" class="button" hidden>Show more results</button>
    </section>"""
    page("research.html", "Search the journal", "Find CrossTalk articles and issues by author, keyword, subject or year.",
         "research", body, script="research")


def build():
    issues, articles = prepare()
    groups = defaultdict(list)
    for a in articles:
        for topic in a["topics"]:
            groups[topic].append(a)
    records = {i["url"].split("/handle/")[1]: (str(i["year"]), i["dateLabel"], i["theme"]) for i in issues}
    replace_block("issues.html", "issues", "\n".join(render(records)))
    collections(issues, articles, groups)
    for idx, i in enumerate(issues):
        issue_page(i, issues[idx - 1] if idx else None, issues[idx + 1] if idx + 1 < len(issues) else None)
    for a in articles:
        article_page(a, groups)
    paths = [p.name for p in Path(".").glob("*.html")]
    paths += [i["path"] for i in issues] + [a["path"] for a in articles if a["code"] not in FEATURED]
    paths += [f"topics/{slug}.html" for slug in TOPICS]
    urls = "\n".join(f'  <url><loc>{BASE}{"" if path == "index.html" else path}</loc></url>' for path in sorted(paths))
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>')
    print(f"Built {len(paths)} pages with {len(articles)} articles in {len(issues)} issues.")


if __name__ == "__main__":
    build()
