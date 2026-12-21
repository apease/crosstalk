# CrossTalk

This is a static journal website for https://crosstalk.nps.edu/. Open
`index.html` or run `python3 -m http.server 8000 --bind 127.0.0.1` for a local
preview. No build or client-side rendering is required. JavaScript enhances the
archive with search.

## Update the archive

Run `python3 refresh_archive.py` to fetch the CrossTalk series from NPS Calhoun.
Review the changes to both `issues.html` and `issues.json`. The JSON index
contains the issue label, publication year, theme when available, and NPS URL.
Keep manual edits outside the issue markers in the HTML.

## Publish a featured article

1. Use an existing article page and BibTeX file as templates. Check the author
   byline and the first and last printed pages in the issue itself. Check the
   PDF viewer page separately because the repository may add a cover sheet.
2. Update the visible summary, citation, canonical URL, social previews,
   citation meta tags and JSON-LD. Link the issue record and the full PDF.
   Reserve `citation_pdf_url` for a standalone paper PDF.
3. Update the featured links and structured data in `index.html` and
   `issues.html`. Add the article URL to `sitemap.xml` and `llms.txt`.
4. Run `python3 check_site.py` from the repository root. Serve the HTML,
   styles, scripts, images, PDF, BibTeX files, issue index, sitemap and text
   files together. Keep the Python maintenance scripts out of the public site.
