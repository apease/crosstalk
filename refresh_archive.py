"""Run python refresh_archive.py to update both the HTML and JSON issue indexes."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

API = "https://calhoun.nps.edu/server/api/discover/search/objects"
SERIES = "fcb7e5ae-3429-46a2-b3b0-c7865552f1fe"


def fetch():
    issues = {}
    page = 0
    while True:
        url = (f"{API}?query=relation.isSeriesOfPublication:{SERIES}"
               f"&sort=dc.date.issued,DESC&size=100&page={page}")
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 CrossTalkArchive/1.0"}), timeout=30) as response:
            result = json.load(response)["_embedded"]["searchResult"]
        for entry in result["_embedded"]["objects"]:
            item = entry["_embedded"]["indexableObject"]
            handle = item["handle"]
            title = item["name"].split("/", 1)[-1].strip().replace("Februrary", "February")
            year = re.search(r"[12][0-9]{3}", title)
            if not year or not re.fullmatch(r"10945/[0-9]+", handle):
                raise ValueError(item["name"])
            themes = item["metadata"].get("dc.title.alternative", [])
            theme = themes[0]["value"].strip() if themes else ""
            issues[handle] = (year.group(), title, theme)
        page += 1
        if page >= result["page"]["totalPages"]:
            break
    if not issues or len(issues) != result["page"]["totalElements"]:
        raise ValueError("Incomplete archive. Retry before publishing.")
    return issues


def render(issues):
    years = defaultdict(list)
    for handle, (year, title, theme) in issues.items():
        label = f"<span>{escape(theme)}</span>" if theme else ""
        key = handle.rsplit("/", 1)[-1]
        image = (f'<img src="covers/{key}.jpg" width="64" height="83" loading="lazy" alt="">'
                 if Path(f"covers/{key}.jpg").is_file() else "")
        years[year].append(
            f'          <li><a href="issues/{key}.html">'
            f'{image}<b>{escape(title)}</b>{label}</a></li>')
    for year in sorted(years, reverse=True):
        yield f'      <details{" open" if year == max(years) else ""}>'
        yield f'        <summary>{year}</summary>'
        yield "        <ul>"
        yield from years[year]
        yield "        </ul>"
        yield "      </details>"


def publish(issues):
    path = Path(__file__).with_name("issues.html")
    start, rest = path.read_text(encoding="utf8").split("<!-- issues -->")
    _, end = rest.split("<!-- end issues -->")
    content = "\n".join(render(issues))
    index = {
        "journal": "CrossTalk: The Journal of Defense Software Engineering",
        "issn": "2160-1593",
        "source": f"https://calhoun.nps.edu/entities/series/{SERIES}",
        "issues": [
            {"year": int(year), "dateLabel": title, "theme": theme or None,
             "url": f"https://calhoun.nps.edu/handle/{handle}"}
            for handle, (year, title, theme) in issues.items()
        ],
    }
    with path.with_suffix(".json").open("w", encoding="utf8", newline="\n") as output:
        json.dump(index, output, indent=2, ensure_ascii=False)
        output.write("\n")
    with path.open("w", encoding="utf8", newline="\n") as output:
        output.write(f"{start}<!-- issues -->\n{content}\n      <!-- end issues -->{end}")


if __name__ == "__main__":
    issues = fetch()
    publish(issues)
    print(f"Indexed {len(issues)} issues")
