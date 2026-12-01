"""Render and probe fictional Arabic, English and bilingual Studio specimens."""

import argparse
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import shutil

import pymupdf

from studio.fixtures import SAMPLES, sample
from studio.render import render


def probe(file, out, label):
    with pymupdf.open(file) as pdf:
        assert 0 < len(pdf) < 6
        fonts = set()
        text = []
        boundary_violations = 0
        for page in pdf:
            words = page.get_text("words")
            assert words, (file, page.number)
            assert abs(page.rect.width-595.3)<2 and abs(page.rect.height-841.9)<2, file
            text.append(page.get_text())
            fonts.update(item[3] for item in page.get_fonts())
            boundary_violations += sum(not page.rect.contains(pymupdf.Rect(*word[:4])) for word in words)
            if page.number == 0:
                page.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),alpha=False).save(out/(label+".png"))
        assert boundary_violations == 0, file
        joined = " ".join(" ".join(text).split())
        assert "Fictional 42" in joined and "2026-04-03" in joined, file
        return {"pages":len(pdf),"fonts":sorted(fonts),"out_of_page_words":boundary_violations,
                "expected_table_and_date":True,"sha256":sha256(file.read_bytes()).hexdigest()}


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    report = {}
    office=shutil.which("soffice")
    with TemporaryDirectory(prefix="legal-phase3d-office-") as temp:
        profile=(Path(temp)/"profile").as_uri()
        documents=out/"word-render"
        documents.mkdir(exist_ok=True)
        for key in SAMPLES:
            title,language,draft=sample(key)
            docx=out/(key+".docx")
            pdf=out/(key+".pdf")
            docx.write_bytes(render(draft,title,language,"review","docx"))
            pdf.write_bytes(render(draft,title,language,"review","pdf"))
            with ZipFile(docx) as archive:
                content=archive.read("word/document.xml").decode()
                assert "<w:tbl>" in content and "<w:pgSz " in content
                assert "PAGE" in archive.read("word/footer1.xml").decode()
                assert language=="en" or "<w:bidi" in content
            entry=report[key]={"language":language,"docx":{"structure":"PASSED","word_pages":"NOT_RUN"},
                               "native_pdf":probe(pdf,out,key+"-pdf")}
            if office:
                result=run([office,f"-env:UserInstallation={profile}","--headless","--convert-to","pdf",
                            "--outdir",str(documents),str(docx)],check=True,capture_output=True,timeout=45)
                assert (documents/(key+".pdf")).is_file(),result.stderr.decode()
                entry["libreoffice"]=probe(documents/(key+".pdf"),out,key+"-word")
        title,lang,before=sample("referral")
        sections=list(before.blocks)
        left=sections[1]
        sections[1]=left.model_copy(update={"text":left.text.replace("2,500","2,750")})
        changed=before.model_copy(update={"blocks":sections})
        native=out/"referral-revisions.docx"
        native.write_bytes(render(changed,title,lang,"tracked","docx",before=before))
        with ZipFile(native) as archive:
            xml=archive.read("word/document.xml")
            assert b"<w:ins " in xml and b"<w:del " in xml and b"<w:delText>" in xml
        if office:
            run([office,f"-env:UserInstallation={profile}","--headless","--convert-to","pdf","--outdir",
                 str(documents),str(native)],check=True,capture_output=True,timeout=45)
            report["native_redline"]=probe(documents/"referral-revisions.pdf",out,"referral-revisions-word")
    (out/"render-results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--output",required=True,type=Path)
    main(cli.parse_args().output.resolve())
