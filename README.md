# CrossTalk

Static journal site for https://crosstalk.nps.edu/. Open `index.html` or run
`python3 -m http.server 8000 --bind 127.0.0.1` for a local preview. Generated
pages are included. Browsing, article metadata and citation downloads work
without JavaScript. Filtering, style selection and copying use JavaScript.

## Update the archive

1. Run `python3 refresh_archive.py` to refresh the dates, themes and NPS
   handles in `issues.json` and the archive list. Review the changes.
2. Use the final numeric part of the Calhoun handle as the key in
   `catalog.json`. Record the NPS PDF bitstream UUID as `file`, along with
   volume and issue number when available. Save a thumbnail of the first
   journal page after the repository wrapper at `covers/<key>.jpg`.
3. Add articles in reading order with title, authors, printed start page
   (`start`) and one-based PDF page (`pdf`). Check both page numbers against
   the actual issue. Supplements, covers and omissions can change offsets
   within an issue. Add `end` only when known. Optional `summary` and
   `keywords` should describe the paper. Article URLs use the issue key
   and PDF page. Preserve old links when correcting a record.
4. Run `python3 build_library.py` from the project root with Python 3.10+
   to rebuild articles, issues, topics, search results, citation tools and
   the sitemap. Review any obsolete files when removing records.
5. Run `python3 check_site.py` to check generated links and metadata. Also
   try a search and export a citation in the browser. Publish the static
   files and subdirectories together, excluding Python scripts and Git data.

## Sources and coverage

The [NPS Calhoun series](https://calhoun.nps.edu/entities/series/fcb7e5ae-3429-46a2-b3b0-c7865552f1fe)
provides the original PDFs, issue metadata and images. Thumbnails show the
first available journal page, which may be an inside page. The catalog is
a partial index derived from tables of contents, article openings and
selected scanned issues. It is not a transcription of every issue.
Verify bylines and page ranges against the linked originals before relying
on them. Topic assignments use title and keyword rules in `build_library.py`.

## Templates and fonts

Edit the shared masthead and footer in `index.html` and keep the other
handwritten root pages in sync. Generated blocks are marked by paired HTML
comments. The three original featured pages retain their editorial summaries
and URLs. Keep their catalog data in sync with their visible text, citation
meta tags and JSON-LD. Use `citation_pdf_url` only for standalone papers.

Source Sans 3 and Source Serif 4 are self-hosted Latin variable fonts
from Fontsource. Their Open Font Licenses are included under `fonts/`.
