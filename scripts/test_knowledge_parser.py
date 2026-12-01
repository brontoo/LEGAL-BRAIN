"""Fictional parser fixtures and reproducible, local OCR measurements."""

import argparse
import json
import os
import time
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from knowledge.legal import passages
from knowledge.parser import ParseError, parse, safe_filename
from knowledge.provider import DOCX, LIMIT
from retrieval.normalization import normalize

FONT = Path(__file__).resolve().parents[1] / "frontend/app/fonts/amiri/Amiri-Regular.ttf"
ARABIC = "المادة ١٢\nتسجل الأجور في دفتر افتراضي."
HELD_OUT = "منطوق الحكم\nرفض الطلب التجريبي رقم ٩٩."


def scan(text, *, low=False):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1100, 330), "white")
    font = ImageFont.truetype(str(FONT), 64)
    draw = ImageDraw.Draw(image)
    for line, phrase in enumerate(text.splitlines()):
        draw.text((1010, 40 + line * 110), phrase, anchor="ra", font=font, fill="black", direction="rtl")
    if low:
        image = image.resize((440, 132)).resize((880, 264))
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def image_pdf(content):
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=612,height=380)
    page.insert_image(pymupdf.Rect(15,15,597,220),stream=content)
    return doc.tobytes()


def digital_pdf():
    import pymupdf

    doc=pymupdf.open()
    page=doc.new_page()
    page.insert_htmlbox(pymupdf.Rect(40,40,540,340),
       '<p dir="rtl">المادة ١٢: تسجل الأجور في دفتر افتراضي.</p><p>Fictional payment register.</p>',
       css='@font-face { font-family: Amiri; src: url(Amiri-Regular.ttf); } p {font-family: Amiri;}',
       archive=pymupdf.Archive(str(FONT.parent)))
    return doc.tobytes()


def docx(text):
    from docx import Document

    document=Document()
    document.add_paragraph(text)
    document.add_table(rows=1, cols=1).cell(0,0).text="Synthetic table value"
    output=BytesIO()
    document.save(output)
    return output.getvalue()


def distance(left, right):
    prev=list(range(len(right)+1))
    for i, a in enumerate(left,1):
        current=[i]
        for j,b in enumerate(right,1):
            current.append(min(current[-1]+1, prev[j]+1, prev[j-1]+(a!=b)))
        prev=current
    return prev[-1]


def benchmark(tessdata):
    records=[]
    for name, corpus, text, low in (("clean Arabic","development",ARABIC,False),
                                    ("degraded Arabic","held_out",HELD_OUT,True),
                                    ("Arabic and English","held_out","عقد تجريبي\nFictional 42",False)):
        started=time.perf_counter()
        [page]=parse("application/pdf",image_pdf(scan(text,low=low)),tessdata=tessdata)
        gold, seen=normalize(text),normalize(page.text)
        records.append({"case":name,"split":corpus,"method":page.method,"page":page.number,
                        "cer":round(distance(gold,seen)/max(len(gold),1),4),
                        "wer":round(distance(gold.split(),seen.split())/max(len(gold.split()),1),4),
                        "line_order_exact":text.splitlines()==page.text.strip().splitlines(),
                        "elapsed_ms":round((time.perf_counter()-started)*1000,2)})
    return records


class Parsing(unittest.TestCase):
    def test_text_html_docx_and_original_offsets(self):
        files = {"text/plain":ARABIC.encode(), "text/html":b"<p>Article 9</p><script>hidden secret</script><p>Synthetic</p>",
                 DOCX:docx("Article 22 Synthetic DOCX")}
        for mime, data in files.items():
            with self.subTest(mime=mime):
                [page]=parse(mime,data)
                self.assertTrue(page.text)
                self.assertNotIn("hidden secret",page.text)
                for chunk in passages(page):
                    self.assertEqual(page.text[chunk.start:chunk.end],chunk.text)
        self.assertIn("Synthetic table value",parse(DOCX,files[DOCX])[0].text)

    def test_digital_arabic_bilingual_pdf(self):
        [page]=parse("application/pdf",digital_pdf())
        self.assertEqual(page.method,"embedded_pdf")
        self.assertIn("Fictional payment register",page.text)
        self.assertTrue(any("\u0600" <= char <= "\u06ff" for char in page.text))

    def test_scanned_arabic_pdf_and_image(self):
        directory=os.environ.get("PHASE3C_TESSDATA")
        self.assertTrue(directory,"Use controlled Arabic tessdata for this suite")
        for mime, content in [("image/png",scan(ARABIC)),("application/pdf",image_pdf(scan(HELD_OUT,low=True)))]:
            [page]=parse(mime,content,tessdata=directory)
            self.assertTrue(page.method.startswith("ocr_"))
            self.assertEqual(page.number,1)
            self.assertTrue(any("\u0600" <= char <= "\u06ff" for char in page.text))

    def test_version_bound_citation_does_not_inherit_normalized_legacy_match(self):
        from uuid import uuid4

        from citations import Citation, Evidence, PassageAnchor, verify_citations

        text = "Synthetic exact Arabic quotation: تسجل الأجور في دفتر افتراضي."
        span = "تسجل الأجور في دفتر افتراضي."
        anchor = PassageAnchor(str(uuid4()),1,0,len(text),"a"*64)
        evidence = [Evidence("L1","1","Fictional",text,anchor=anchor)]
        self.assertEqual(verify_citations([Citation("L1",span)], evidence).verified[0].anchor,anchor)
        self.assertFalse(verify_citations([Citation("L1","تسجل الاجور في دفتر افتراضي.")], evidence).verified)

    def test_corruption_size_signature_and_timeout(self):
        for mime, data, reason in (("text/plain",b"x"*(LIMIT+1),"size_limit"),("application/pdf",b"not pdf","signature"),
                                   ("application/pdf",b"%PDF-broken","parser_failed"),("text/plain",b"","size_limit")):
            with self.subTest(mime=mime,reason=reason), self.assertRaisesRegex(ParseError,reason):
                parse(mime,data)
        with self.assertRaisesRegex(ParseError,"parser_timeout"):
            parse("text/plain",b"Synthetic",timeout=0.001)
        self.assertNotIn("/",safe_filename("../../tmp/\x00law.pdf"))

    def test_zip_limits_and_active_docx(self):
        for name, payload, expected in [("../escape",b"synthetic","zip_limits"),
                                         ("word/vbaProject.bin",b"nonexecutable test marker","active_docx"),
                                         ("padding",b"a"*1_000_000,"zip_limits")]:
            with self.subTest(name=name):
                from zipfile import ZIP_DEFLATED

                output=BytesIO()
                with ZipFile(output,"w",compression=ZIP_DEFLATED) as archive:
                    archive.writestr("[Content_Types].xml","<Types/>")
                    archive.writestr("word/document.xml","<doc/>")
                    archive.writestr(name,payload)
                with self.assertRaisesRegex(ParseError,expected):
                    parse(DOCX,output.getvalue())


if __name__ == "__main__":
    if "--benchmark" in __import__("sys").argv:
        parser=argparse.ArgumentParser()
        parser.add_argument("--benchmark",required=True,type=Path)
        args=parser.parse_args()
        results=benchmark(os.environ["PHASE3C_TESSDATA"])
        args.benchmark.write_text(json.dumps({"fixture_only":True,"records":results},indent=2)+"\n")
    else:
        unittest.main()
