"""Bounded extraction with page provenance. No document content is executed."""

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import asdict, dataclass
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from .provider import DOCX, LIMIT

MIME = frozenset(("application/pdf", DOCX, "text/plain", "text/html", "image/jpeg", "image/png", "image/tiff"))
PAGE_LIMIT = 120
TOTAL_TEXT_LIMIT = 900_000


class ParseError(Exception):
    pass


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    method: str
    parser: str


def safe_filename(name):
    filtered = "".join(char for char in unicodedata.normalize("NFC", name)
                       if char.isalnum() or char in " .()-_")
    return filtered.strip(" .")[:120] or "source"


def inspect_signature(mime, content):
    if mime not in MIME:
        raise ParseError("unsupported_mime")
    if not 0 < len(content) <= LIMIT:
        raise ParseError("size_limit")
    signatures = {"application/pdf": (b"%PDF-",), DOCX: (b"PK\x03\x04",),
                  "image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG\r\n\x1a\n",),
                  "image/tiff": (b"II*\x00", b"MM\x00*")}
    if mime in signatures and not content.startswith(signatures[mime]):
        raise ParseError("signature_mismatch")
    if mime in ("text/plain", "text/html"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeError as exc:
            raise ParseError("invalid_utf8") from exc
        if "\x00" in text or any(ord(c) < 32 and c not in "\r\n\t" for c in text):
            raise ParseError("invalid_text_bytes")
        if mime == "text/html" and not re.search(r"<(?:!doctype\s+html|html|body|main|div|table|p|h[1-6])\b", text, re.I):
            raise ParseError("signature_mismatch")


def parse(mime, content, *, timeout=45, tessdata=None):
    """Run a separate process, including child OCR, with a bounded wall clock."""
    inspect_signature(mime, content)
    args = [sys.executable, "-m", "knowledge.parser", mime]
    if tessdata:
        args.append(str(tessdata))
    child = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             start_new_session=True)
    try:
        output, _ = child.communicate(content, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.communicate()
        raise ParseError("parser_timeout") from exc
    if child.returncode:
        raise ParseError("parser_failed")
    data = json.loads(output)
    if "error" in data:
        raise ParseError(data["error"])
    return [Page(**item) for item in data["pages"]]


def ocr(image, directory, tessdata):
    path = directory / "page.png"
    image.convert("RGB").save(path)
    args = ["tesseract", str(path), "stdout", "-l", "ara+eng", "--psm", "3"]
    if tessdata:
        args += ["--tessdata-dir", tessdata]
    result = subprocess.run(args, capture_output=True, timeout=15, check=False,
                            env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    if result.returncode:
        raise ParseError("ocr_unavailable_or_failed")
    return result.stdout.decode("utf-8")


def extract(mime, content, tessdata=None):
    inspect_signature(mime, content)
    if mime == "text/plain":
        return [Page(1, content.decode("utf-8-sig"), "logical_text", "utf8")]
    if mime == "text/html":
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(content.decode("utf-8-sig"), "html.parser")
        for inert in soup(["script", "style", "iframe", "object", "noscript", "template"]):
            inert.decompose()
        return [Page(1, soup.get_text("\n", strip=True), "logical_text", "beautifulsoup4-" + version("beautifulsoup4"))]
    if mime == DOCX:
        return docx_pages(content)
    from PIL import Image, ImageSequence

    Image.MAX_IMAGE_PIXELS = 16_000_000
    with tempfile.TemporaryDirectory(prefix="knowledge-ocr-") as root:
        directory = Path(root)
        if mime == "application/pdf":
            import pymupdf

            with pymupdf.open(stream=content, filetype="pdf") as doc:
                if doc.needs_pass or not 0 < len(doc) <= PAGE_LIMIT or doc.xref_length() > 60000:
                    raise ParseError("pdf_limits")
                if doc.embfile_count() or any(re.search(r"/(?:JavaScript|JS|Launch)\b", doc.xref_object(i))
                                             for i in range(1, doc.xref_length())):
                    raise ParseError("active_pdf")
                result = []
                for idx, page in enumerate(doc, 1):
                    text = page.get_text("text", sort=True)
                    if len(text.strip()) >= 12:
                        result.append(Page(idx, text, "embedded_pdf", "pymupdf-" + version("PyMuPDF")))
                    else:
                        if page.rect.width * page.rect.height * 9 > Image.MAX_IMAGE_PIXELS:
                            raise ParseError("page_pixels")
                        pixmap = page.get_pixmap(dpi=180, alpha=False)
                        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                        result.append(Page(idx, ocr(image, directory, tessdata), "ocr_pdf", "tesseract-ara+eng"))
                return result
        with Image.open(BytesIO(content)) as image:
            if image.n_frames > PAGE_LIMIT:
                raise ParseError("image_pages")
            return [Page(idx, ocr(page, directory, tessdata), "ocr_image", "tesseract-ara+eng")
                    for idx, page in enumerate(ImageSequence.Iterator(image), 1)]


def docx_pages(content):
    with ZipFile(BytesIO(content)) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if (len(entries) > 1000 or len(names) != len(entries)
                or sum(entry.file_size for entry in entries) > 40_000_000
                or any(entry.flag_bits & 1 or entry.file_size > 200 * max(entry.compress_size, 1)
                       or entry.filename.startswith(("/", "\\")) or "\\" in entry.filename
                       or ".." in entry.filename.split("/") for entry in entries)):
            raise ParseError("zip_limits")
        if "[Content_Types].xml" not in names or "word/document.xml" not in names:
            raise ParseError("invalid_docx")
        if any("vbaproject" in name.lower() or name.startswith("word/embeddings/") for name in names):
            raise ParseError("active_docx")
        raw = archive.read("word/document.xml")
        if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
            raise ParseError("unsafe_xml")
        tree = ElementTree.fromstring(raw)
        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        text = "\n".join("".join(node.text or "" for node in paragraph.iter(namespace + "t"))
                         for paragraph in tree.iter(namespace + "p"))
        return [Page(1, text, "logical_docx", "ooxml-elementtree")]


if __name__ == "__main__":
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (35, 40))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
    try:
        pages = extract(sys.argv[1], sys.stdin.buffer.read(LIMIT + 1), sys.argv[2] if len(sys.argv) > 2 else None)
        if (not pages or any(not page.text.strip() or len(page.text) > 250000 for page in pages)
                or sum(len(page.text) for page in pages) > TOTAL_TEXT_LIMIT):
            raise ParseError("incomplete_extraction")
        print(json.dumps({"pages": [asdict(page) for page in pages]}, ensure_ascii=False))
    except ParseError as exc:
        print(json.dumps({"error": str(exc)}))
    except Exception:
        print(json.dumps({"error": "parser_failed"}))
