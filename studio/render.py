"""Local rendering from the canonical record, with no remote assets."""

from datetime import UTC, datetime
from html import escape
from io import BytesIO
from pathlib import Path
import re
from unicodedata import bidirectional

from .domain import Block, Run

FONTS = Path(__file__).resolve().parents[1] / "frontend/app/fonts"
BIDI_TOKEN = re.compile(r"(?:[A-Z]{2,5}\s+)?[0-9]+(?:[.,/:-][0-9]+)+")
FORMATS = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
           "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
DRAFT = {"ar": "مسودّة داخلية للمراجعة البشرية", "en": "INTERNAL REVIEW DRAFT"}


def cell_direction(text, default):
    strong = next((bidirectional(char) for char in text if bidirectional(char) in ("L", "R", "AL")), None)
    return ("ltr" if strong == "L" else "rtl") if strong else default


def appendix(draft, findings, mode, diff):
    extra = []
    if mode == "annotated":
        extra.extend(Block(label="Internal review note", text=note.text) for note in draft.notes)
    if mode == "evidence":
        for finding in findings:
            source = finding["source"]
            extra.append(Block(label="Evidence · " + finding["stance"], text=(
                f"Source {source['document']} · Version {source['version']} · Page {source['page']}\n"
                f"SHA-256 {source['source_digest']}\n{finding['quote']}\n"
                f"{finding['dimensions']['quotation']} · {finding['dimensions']['proposition']}")))
    if mode == "comparison":
        extra.extend(Block(label=(change["after"] or change["before"]).label, text=(
            "Before:\n" + (change["before"].text if change["before"] else "") +
            "\nAfter:\n" + (change["after"].text if change["after"] else ""))) for change in diff["changes"])
    return extra


def trackable(before, after):
    """The native proof covers ordered, plain-text replacements in existing text blocks."""
    if [block.id for block in before.blocks] != [block.id for block in after.blocks]:
        return False
    differs = False
    for a,b in zip(before.blocks, after.blocks):
        if a == b:
            continue
        if a.kind in ("table","page_break") or a.model_dump(exclude={"text","runs"}) != b.model_dump(exclude={"text","runs"}):
            return False
        if any(run.bold or run.italic or run.underline or run.link for run in a.runs+b.runs):
            return False
        differs = differs or a.text != b.text
    return differs


def render(draft, title, language, mode, format, findings=(), before=None):
    from .domain import comparison

    diff = comparison(before.blocks, draft.blocks) if before else None
    text = [*draft.blocks, *appendix(draft, findings, mode, diff)] if mode not in ("clean", "tracked") else draft.blocks
    banner = "" if mode == "clean" else (DRAFT[language] if language in DRAFT else " / ".join(DRAFT.values()))
    if format == "xlsx":
        return make_xlsx(draft.blocks, title, language, banner)
    if format == "docx":
        file = make_docx(text, title, language, banner, diff if mode == "tracked" else None)
    else:
        file = make_pdf(text, title, language, banner)
    if not 0 < len(file) <= 12 * 1024 * 1024:
        raise ValueError("export_size")
    return file


def make_docx(blocks, title, language, banner, tracked=None):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt

    doc = Document()
    doc.core_properties.title = title
    doc.core_properties.author = "LEGAL BRAIN"
    doc.core_properties.subject = "Internal review" if banner else "Reviewed document"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(24)
    sec.top_margin = sec.bottom_margin = Mm(24)

    def append_tag(parent, tag, attributes=None):
        node = OxmlElement("w:" + tag)
        for key, value in (attributes or {}).items():
            node.set(qn("w:" + key), str(value))
        parent.append(node)
        return node

    def place(p, block):
        rtl = block.direction == "rtl"
        props = p._p.get_or_add_pPr()
        if rtl:
            marker = OxmlElement("w:bidi")
            props.insert_element_before(marker, "w:spacing", "w:ind", "w:jc", "w:rPr")
        directions = {"center": WD_ALIGN_PARAGRAPH.CENTER, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                      "start": WD_ALIGN_PARAGRAPH.RIGHT if rtl else WD_ALIGN_PARAGRAPH.LEFT,
                      "end": WD_ALIGN_PARAGRAPH.LEFT if rtl else WD_ALIGN_PARAGRAPH.RIGHT}
        if block.align in ("start","end"):
            props.get_or_add_jc().set(qn("w:val"),block.align)
        else:
            p.alignment = directions[block.align]
        indent = Mm(5 * block.indent)
        if rtl:
            p.paragraph_format.right_indent = indent
        else:
            p.paragraph_format.left_indent = indent
        p.paragraph_format.line_spacing = {"single":1.0,"one_and_half":1.5,"double":2.0}[block.spacing]

    def run(p, value, block):
        from docx.opc.constants import RELATIONSHIP_TYPE
        text = BIDI_TOKEN.sub(lambda match:"\u200e"+match.group()+"\u200e",value.text) if block.direction=="rtl" else value.text
        r = p.add_run(text)
        r.bold, r.italic, r.underline = value.bold, value.italic, value.underline or bool(value.link)
        r.font.name = "Amiri" if block.font == "serif" else "Noto Kufi Arabic"
        r.font.size = Pt(block.size)
        props = r._r.get_or_add_rPr()
        props.rFonts.set(qn("w:cs"), r.font.name)
        append_tag(props, "szCs", {"val": block.size*2})
        if block.direction == "rtl":
            r.font.rtl = any("\u0600" <= ch <= "\u08ff" for ch in value.text)
        if value.link:
            link = append_tag(p._p, "hyperlink")
            link.set(qn("r:id"), doc.part.relate_to(value.link, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
            link.append(r._r)
        return r

    def paragraph(p, block, content=None):
        place(p, block)
        values = [Run(text=content, bold=True)] if content is not None else (block.runs or [Run(text=block.text)])
        for value in values:
            run(p, value, block)

    if banner:
        sec.header.paragraphs[0].text = banner
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    append_tag(footer._p, "fldSimple", {"instr": "PAGE"})
    paragraph(doc.add_paragraph(style="Title"), Block(label="", direction="rtl" if language=="ar" else "auto", size=20), title)
    edits = {change["block"]:change for change in tracked["changes"]} if tracked else {}
    revision_id = 0
    counters = [0, 0, 0, 0]
    for block in [*blocks, *[v["before"] for v in edits.values() if v["after"] is None]]:
        if block.kind == "page_break":
            doc.add_page_break()
            continue
        if block.label:
            paragraph(doc.add_paragraph(style="Heading 1"), block, block.label)
        if block.kind == "table":
            table = doc.add_table(rows=len(block.rows), cols=len(block.rows[0]))
            table.style = "Table Grid"
            if block.direction == "rtl":
                append_tag(table._tbl.tblPr, "bidiVisual")
            for index, row in enumerate(block.rows):
                for column, cell in enumerate(row):
                    paragraph(table.cell(index,column).paragraphs[0], block.model_copy(update={
                        "text":cell, "runs":[], "kind":"paragraph", "rows":[],
                        "direction":cell_direction(cell, block.direction)}))
            continue
        p = doc.add_paragraph()
        place(p, block)
        if block.kind == "bullet":
            run(p, Run(text="• "), block)
        if block.kind == "number":
            counters[block.indent] += 1
            counters[block.indent+1:] = [0]*(3-block.indent)
            run(p, Run(text=".".join(str(x) for x in counters[:block.indent+1] if x)+". "), block)
        if block.id in edits:
            for status, old, new in edits[block.id]["words"]:
                if status == "equal":
                    run(p,Run(text=old),block)
                    continue
                for text, action in ((old,"del"),(new,"ins")):
                    if text:
                        r = run(p,Run(text=text),block)
                        if action == "del":
                            for node in r._r.findall(qn("w:t")):
                                node.tag = qn("w:delText")
                        revision_id += 1
                        append_tag(p._p, action, {"id":revision_id,"date":datetime.now(UTC).isoformat(),
                                                   "author":"LEGAL BRAIN comparison"}).append(r._r)
        else:
            for value in block.runs or [Run(text=block.text)]:
                run(p,value,block)
    result = BytesIO()
    doc.save(result)
    return result.getvalue()


def make_pdf(blocks, title, language, banner):
    import pymupdf

    def format_run(run, rtl=False):
        rendered = BIDI_TOKEN.sub(lambda match:"\u200e"+match.group()+"\u200e",run.text) if rtl else run.text
        text = escape(rendered).replace("\n", "<br>")
        for enabled, html_tag in ((run.bold,"b"),(run.italic,"i"),(run.underline,"u")):
            if enabled:
                text = f"<{html_tag}>{text}</{html_tag}>"
        return text

    sections = [[]]
    counters = [0, 0, 0, 0]
    for part in blocks:
        if part.kind == "page_break":
            if sections[-1]:
                sections.append([])
            continue
        fragments = sections[-1]
        direction = part.direction if part.direction != "auto" else ("rtl" if language == "ar" else "ltr")
        # MuPDF interprets physical left and right relative to HTML dir.
        align = {"start":"left","end":"right","center":"center","justify":"justify"}[part.align]
        side = "right" if direction=="rtl" else "left"
        family = "Amiri" if part.font == "serif" else "Kufi"
        style = f'text-align:{align}; font-family:{family}; font-size:{part.size}pt; margin-{side}:{5*part.indent}mm'
        fragments.append(f'<div dir="{direction}" style="{style}">')
        if part.label:
            fragments.append(f'<h2 dir="{direction}" style="text-align:{align}">{escape(part.label)}</h2>')
        if part.kind == "table":
            fragments.append("<table>")
            for row in part.rows:
                fragments.append("<tr>"+"".join(
                    f'<td dir="{cell_direction(cell, direction)}">{escape(cell)}</td>' for cell in row)+"</tr>")
            fragments.append("</table>")
        else:
            body = "".join(format_run(run, direction=="rtl") for run in part.runs or [Run(text=part.text)])
            if part.kind == "bullet":
                body = "• " + body
            if part.kind == "number":
                counters[part.indent] += 1
                counters[part.indent+1:] = [0]*(3-part.indent)
                body = ".".join(str(x) for x in counters[:part.indent+1] if x) + ". " + body
            leading = {"single":1.2,"one_and_half":1.55,"double":1.95}[part.spacing]
            fragments.append(f'<p dir="{direction}" style="line-height:{leading};text-align:{align}">{body}</p>')
        fragments.append("</div>")
    css = """@font-face {font-family:Amiri;src:url(amiri/Amiri-Regular.ttf);}
             @font-face {font-family:Amiri;src:url(amiri/Amiri-Bold.ttf);font-weight:bold;}
             @font-face {font-family:Kufi;src:url(noto-kufi-arabic/NotoKufiArabic-Variable.ttf);}
             body {font-family:Amiri;color:#26384a;} h1 {font-size:24pt;color:#18384f;}
             h2 {font-size:17pt;color:#18384f;margin-bottom:3pt;} p {margin-top:0;margin-bottom:8pt;}
             table {width:100%;border-collapse:collapse;} td {border:0.5pt solid #718096;padding:4pt;}"""
    file = BytesIO()
    writer = pymupdf.DocumentWriter(file)
    media = pymupdf.paper_rect("a4")
    body = pymupdf.Rect(61,61,media.width-61,media.height-61)
    pages = 0
    try:
        for index, fragments in enumerate(sections):
            if not fragments and index:
                continue
            heading = f'<h1 dir="{"rtl" if language=="ar" else "ltr"}">{escape(title)}</h1>' if not index else ""
            story = pymupdf.Story(heading+"".join(fragments),user_css=css,archive=pymupdf.Archive(str(FONTS)))
            more = True
            while more:
                pages += 1
                if pages > 40:
                    raise ValueError("render_page_limit")
                more, _ = story.place(body)
                device = writer.begin_page(media)
                story.draw(device)
                writer.end_page()
    finally:
        writer.close()
    with pymupdf.open(stream=file.getvalue(),filetype="pdf") as pdf:
        pdf.set_metadata({"title": title, "author": "LEGAL BRAIN"})
        for page in pdf:
            if banner:
                page.insert_htmlbox(pymupdf.Rect(61,26,media.width-61,49),
                    '<p dir="auto" style="margin:0;color:#435870">'+escape(banner)+"</p>",
                    css=css,archive=pymupdf.Archive(str(FONTS)))
            page.insert_text((media.width/2,media.height-32),str(page.number+1),fontsize=9)
        return pdf.tobytes(garbage=3,deflate=True)


def original_page(content, mime, number):
    import pymupdf

    with pymupdf.open(stream=content,filetype={"application/pdf":"pdf","image/png":"png",
                                     "image/jpeg":"jpeg","image/tiff":"tiff"}[mime]) as doc:
        if not 1 <= number <= len(doc):
            raise ValueError("invalid_page")
        page = doc[number-1]
        scale = min(1.2, 1450/max(page.rect.height,page.rect.width))
        return page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False,annots=False).tobytes("png")


#: قيمة الخلية: رقمٌ إن كان رقماً، ونصٌّ إن لم يكن.
#:
#: ⚠️ والتحويل إلى رقم مقصود: بلا أرقامٍ حقيقية لا معنى لصيغة `SUM`، والورقة
#:    تصير جدولاً ملوّناً لا ورقة عمل. والفاصلات والأرقام العربية-الهندية
#:    تُطبَّع أولاً، وإلا صار «١٠٠٬٠٠٠» نصّاً.
def _cell_value(raw):
    text = str(raw if raw is not None else "").strip()
    if not text:
        return None
    digits = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    cleaned = digits.replace("٬", "").replace(",", "").replace(" ", "")
    cleaned = cleaned.replace("٪", "%")
    try:
        if cleaned.endswith("%"):
            return float(cleaned[:-1]) / 100
        return float(cleaned)
    except ValueError:
        return text


def _numeric_columns(rows):
    """أعمدة الجدول التي تحمل أرقاماً في صفوفها كلها — هي وحدها ما يُجمع."""
    width = max((len(row) for row in rows), default=0)
    columns = []
    for index in range(width):
        values = [row[index] if index < len(row) else "" for row in rows[1:]]
        numbers = [_cell_value(value) for value in values]
        if values and all(isinstance(value, float) for value in numbers):
            columns.append(index)
    return columns


def make_xlsx(blocks, title, language, banner):
    """مصنّف Excel من المسودّة: النصّ في ورقة، وكل جدول في ورقةٍ بصيغٍ حقيقية.

    ⚠️ **والصيغ لا القيم**: صفّ الإجمالي يُكتب `=SUM(...)` لا مجموعاً محسوباً هنا،
    وورقة الملخص تشير إلى أوراق الجداول بصيغٍ أيضاً. السبب أنّ المحامي يفتح
    الملف ليعمل فيه: القيمة المحسوبة سلفاً تصير حجراً لا يُحدَّث إذا عدّل صفاً.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    arabic = language != "en"
    book = Workbook()
    text_sheet = book.active
    text_sheet.title = "المستند" if arabic else "Document"
    text_sheet.sheet_view.rightToLeft = arabic
    text_sheet.cell(row=1, column=1, value=title).font = Font(bold=True, size=14)
    line = 2
    if banner:
        text_sheet.cell(row=line, column=1, value=banner)
        line += 1
    tables = []
    for block in blocks:
        if block.kind == "table" and block.rows:
            tables.append(block)
            text_sheet.cell(row=line, column=1,
                            value=f"[{(block.label or '')} — {'ورقة' if arabic else 'sheet'} {len(tables)}]")
            line += 1
        elif (block.text or "").strip():
            cell = text_sheet.cell(row=line, column=1, value=block.text)
            cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="right" if arabic else "left")
            line += 1
    text_sheet.column_dimensions["A"].width = 90

    summary = book.create_sheet("الملخص" if arabic else "Summary")
    summary.sheet_view.rightToLeft = arabic
    summary.append(["الجدول" if arabic else "Table", "الصفوف" if arabic else "Rows",
                    "الأعمدة المجموعة" if arabic else "Summed columns"])
    for index, block in enumerate(tables, start=1):
        name = ("جدول %d" % index) if arabic else ("Table %d" % index)
        sheet = book.create_sheet(name)
        sheet.sheet_view.rightToLeft = arabic
        for row in block.rows:
            sheet.append([_cell_value(value) for value in row])
        summed = _numeric_columns(block.rows)
        if block.rows and summed:
            last = len(block.rows)
            total_row = len(block.rows) + 1
            sheet.cell(row=total_row, column=1,
                       value="الإجمالي" if arabic else "Total").font = Font(bold=True)
            for column in summed:
                letter = get_column_letter(column + 1)
                cell = sheet.cell(row=total_row, column=column + 1, value=f"=SUM({letter}2:{letter}{last})")
                cell.font = Font(bold=True)
        for column in range(1, max((len(row) for row in block.rows), default=1) + 1):
            sheet.column_dimensions[get_column_letter(column)].width = 22
        summary.append([name, f"=COUNTA('{name}'!A2:A{max(len(block.rows), 2)})",
                        ", ".join(get_column_letter(column + 1) for column in summed) or "—"])
    summary.column_dimensions["A"].width = 24
    summary.column_dimensions["B"].width = 12
    summary.column_dimensions["C"].width = 20

    import io

    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
