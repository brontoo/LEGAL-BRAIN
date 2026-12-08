"""Extract the original source URL of each saved HTML law page.

Usage:
    python scripts/extract_law_urls.py <folder-with-html> <out.csv>

Why this works: Chrome/Edge "Webpage, complete" saves begin with a comment
    <!-- saved from url=(0043)https://elaws.moj.gov.ae/... -->
and most portals also emit <link rel="canonical"> or <meta property="og:url">.
The script tries all three, in that order, and reports the files it could not
resolve so they can be filled by hand.

Output columns: file_name,title,url,source
Join it with the Supabase export on file_name:
    select distinct document_name, source_file
      from public.legal_documents
     where coalesce(source_file,'') <> ''
     order by 1;
"""
import csv
import html
import pathlib
import re
import sys

SAVED_FROM = re.compile(r"saved from url=\(\d+\)\s*(\S+)", re.I)
CANONICAL = re.compile(
    r"<link[^>]+rel=[\"']canonical[\"'][^>]*href=[\"']([^\"']+)[\"']", re.I)
CANONICAL_REV = re.compile(
    r"<link[^>]+href=[\"']([^\"']+)[\"'][^>]*rel=[\"']canonical[\"']", re.I)
OG_URL = re.compile(
    r"<meta[^>]+property=[\"']og:url[\"'][^>]*content=[\"']([^\"']+)[\"']", re.I)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def read_head(path, limit=65536):
    with path.open("rb") as handle:
        raw = handle.read(limit)
    for encoding in ("utf-8", "cp1256", "latin-1"):
        try:
            return raw.decode(encoding, errors="ignore")
        except LookupError:
            continue
    return raw.decode("utf-8", errors="ignore")


def resolve(path):
    head = read_head(path)
    for pattern, source in (
        (SAVED_FROM, "saved_from"),
        (CANONICAL, "canonical"),
        (CANONICAL_REV, "canonical"),
        (OG_URL, "og:url"),
    ):
        match = pattern.search(head)
        if match:
            url = html.unescape(match.group(1)).strip()
            if url.lower().startswith(("http://", "https://")):
                return url, source
    title = TITLE.search(head)
    return None, "unresolved"


def main(folder, output):
    root = pathlib.Path(folder)
    if not root.is_dir():
        raise SystemExit(f"not a folder: {root}")
    files = sorted(
        [p for p in root.rglob("*") if p.suffix.lower() in (".html", ".htm", ".mhtml")])
    if not files:
        raise SystemExit("no HTML files found")
    rows = []
    unresolved = 0
    for path in files:
        url, source = resolve(path)
        if url is None:
            unresolved += 1
        rows.append((path.name, path.stem, url or "", source))
    with open(output, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file_name", "title", "url", "source"])
        writer.writerows(rows)
    print(f"files={len(files)} resolved={len(files) - unresolved} unresolved={unresolved}")
    print(f"written: {output}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
