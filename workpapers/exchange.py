"""Bounded XLSX reconciliation and styled snapshot exports."""
from base64 import b64decode
from binascii import Error as EncodingError
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID
import re
from zipfile import BadZipFile, ZipFile

from defusedxml.ElementTree import fromstring
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import Field, model_validator

from clm.domain import Model, Short
from knowledge.parser import safe_filename

class Upload(Model):
    filename: Short
    worksheet: Short = ""
    base64: str = Field(max_length=600000)

class Mapping(Upload):
    worksheet: Short
    mapping: dict[str,int] = Field(min_length=1,max_length=24)

class ImportRow(Model):
    row: int = Field(ge=2,le=251)
    action: Literal["create","skip","update","review"]
    target: UUID | None = None
    expected: int = Field(0,ge=0)
    corrections: dict = Field(default_factory=dict,max_length=24)

    @model_validator(mode="after")
    def update_target(self):
        if (self.action=="update")!=(self.target is not None and self.expected>0):
            raise ValueError("update_target_and_version_required")
        return self

class Confirm(Model):
    confirm: Literal[True]
    decisions: list[ImportRow] = Field(min_length=1,max_length=250)

def workbook_bytes(body):
    try:
        raw=b64decode(body.base64,validate=True)
    except EncodingError as exc:
        raise ValueError("invalid_workbook_encoding") from exc
    if not 0<len(raw)<=450000 or not body.filename.lower().endswith(".xlsx"):
        raise ValueError("xlsx_required")
    try:
        with ZipFile(BytesIO(raw)) as z:
            entries=z.infolist()
            if len(entries)>125 or sum(item.file_size for item in entries)>4_000_000:
                raise ValueError("workbook_expansion_limit")
            names=[item.filename for item in entries]
            if len(set(names))!=len(names):
                raise ValueError("duplicate_archive_entry")
            for item in entries:
                path=PurePosixPath(item.filename)
                name=item.filename.lower()
                if path.is_absolute() or ".." in path.parts or "\\" in item.filename or item.flag_bits&1:
                    raise ValueError("invalid_archive_entry")
                if any(piece in name for piece in ("vbaproject","macrosheet","external-link","externallink",
                        "oleobject","customui","embeddings/","activex/","connections.xml","querytables/")):
                    raise ValueError("active_workbook_content")
                if name.endswith(".xml") or name.endswith(".rels"):
                    xml=fromstring(z.read(item))
                    if any(node.attrib.get("TargetMode","").lower()=="external" for node in xml.iter()):
                        raise ValueError("external_workbook_relationship")
                    if name=="[content_types].xml" and any("macroenabled" in str(node.attrib).lower() for node in xml.iter()):
                        raise ValueError("macro_workbook")
                    if name.startswith("xl/worksheets/") and name.endswith(".xml"):
                        cell_count=sum(node.tag.rsplit("}",1)[-1]=="c" for node in xml.iter())
                        if cell_count>8100:
                            raise ValueError("workbook_cell_limit")
        book=load_workbook(BytesIO(raw),read_only=True,data_only=False,keep_links=False)
    except Exception as exc:
        if isinstance(exc,ValueError):
            raise
        raise ValueError("workbook_unreadable") from exc
    return raw,book

def normalize_source(value):
    if isinstance(value,(datetime,date)):
        return value.isoformat()
    return value

def inspect_workbook(body,worksheet=None):
    raw,book=workbook_bytes(body)
    try:
        visible=[sheet.title for sheet in book.worksheets if sheet.sheet_state=="visible"]
        if not visible or (worksheet and worksheet not in visible):
            raise ValueError("visible_worksheet_required")
        sheet=book[worksheet or visible[0]]
        if (sheet.max_row or 0)>251 or (sheet.max_column or 0)>32:
            raise ValueError("workbook_dimension_limit")
        source=[]
        for line,cells in enumerate(sheet.iter_rows(min_row=1,max_row=251,max_col=32),1):
            values={str(index):normalize_source(cell.value) for index,cell in enumerate(cells,1)
                    if cell.data_type!="f" and cell.value is not None}
            formulas=[index for index,cell in enumerate(cells,1) if cell.data_type=="f"]
            if values or formulas:
                source.append({"row":line,"values":values,"formulas":formulas})
        if not source or source[0]["row"]!=1 or source[0]["formulas"]:
            raise ValueError("invalid_header")
        header={key:str(value).strip()[:180] for key,value in source[0]["values"].items()}
        normalized=[name.casefold() for name in header.values()]
        if not normalized or "" in normalized or len(set(normalized))!=len(normalized):
            raise ValueError("invalid_or_duplicate_header")
        data=source[1:]
        result={"filename":safe_filename(body.filename),"digest":sha256(raw).hexdigest(),
                "worksheet":sheet.title,"worksheets":visible,"header":header,"count":len(data)}
        return raw,result,data
    finally:
        book.close()

def display(value):
    if isinstance(value,dict) and set(value)>={"amount","currency"}:
        return f"{value['currency']} {value['amount']}"
    if isinstance(value,list):
        return ", ".join(map(str,value))
    return "" if value is None else str(value)

def cell_value(cell,value,kind=""):
    if value is None:
        return
    if isinstance(value,dict) and set(value)>={"amount","currency"}:
        amount=str(value["amount"])
        # Excel stores numbers as binary doubles with at most 15 significant digits.
        if len(amount.replace(".","").replace("-","").lstrip("0"))<=15:
            cell.value=Decimal(amount)
            cell.number_format=f'"{value["currency"]}" #,##0.00########'
        else:
            cell.value=display(value)
    elif kind=="date" or type(value) is date:
        cell.value=date.fromisoformat(str(value))
        cell.number_format="yyyy-mm-dd"
    elif isinstance(value,(int,bool,Decimal)):
        cell.value=value
    else:
        cell.value=display(value)
    if isinstance(cell.value,str):
        cell.data_type="s"  # Force literal strings, including values beginning with Excel operators.

def make_xlsx(title,fields,rows,language,metadata,analytics):
    book=Workbook()
    sheet=book.active
    sheet.title="Register"
    sheet.sheet_view.rightToLeft=language=="ar"
    sheet.freeze_panes="A2"
    for index,(key,label,kind) in enumerate(fields,1):
        cell=sheet.cell(1,index)
        cell_value(cell,label)
        cell.fill=PatternFill("solid",fgColor="52718B")
        cell.font=Font(bold=True,color="FFFFFF")
        cell.alignment=Alignment(horizontal="right" if language=="ar" else "left")
        sheet.column_dimensions[get_column_letter(index)].width=max(16,min(40,len(label)+8))
        for row_index,row in enumerate(rows,2):
            cell=sheet.cell(row_index,index)
            cell_value(cell,row["data"].get(key),kind)
            if row_index%2==0:
                cell.fill=PatternFill("solid",fgColor="EFF4F8")
    sheet.auto_filter.ref=sheet.dimensions
    summary=book.create_sheet("Summary")
    summary.sheet_view.rightToLeft=language=="ar"
    for i,(label,value) in enumerate((("Title",title),("Exported",date.today().isoformat()),("Scope",metadata),
                ("Visible record count",len(rows))),1):
        cell_value(summary.cell(i,1),label)
        cell_value(summary.cell(i,2),value)
    groups=analytics.get("groups",{})
    if groups:
        summary.append(["Group","Count"])
        for group,count in groups.items():
            cell_value(summary.cell(summary.max_row+1,1),group)
            summary.cell(summary.max_row,2,count)
        chart=BarChart()
        chart.title="Visible record counts"
        chart.add_data(Reference(summary,min_col=2,min_row=5,max_row=summary.max_row),titles_from_data=True)
        chart.set_categories(Reference(summary,min_col=1,min_row=6,max_row=summary.max_row))
        summary.add_chart(chart,"D5")
    buffer=BytesIO()
    book.save(buffer)
    return buffer.getvalue()

def make_pdf(title,fields,rows,language,metadata):
    import pymupdf
    from studio.render import FONTS

    direction="rtl" if language=="ar" else "ltr"
    def row_html(items,tag):
        cells=[]
        for item in items:
            value=display(item)
            rtl=bool(re.search(r"[\u0600-\u08ff]",value))
            cells.append(f'<{tag} class="{"ar" if rtl else "latin"}" dir="{"rtl" if rtl else "ltr"}">{escape(value)}</{tag}>')
        return "<tr>"+"".join(cells)+"</tr>"
    heading=row_html([name for _,name,_ in fields],"th")
    width=min(760,max(480,110*len(fields)))
    media=pymupdf.paper_rect("a4")
    if len(fields)>4:
        media=pymupdf.Rect(0,0,media.height,media.width)
    font=pymupdf.Archive(str(FONTS))
    css="""@font-face{font-family:Amiri;src:url(amiri/Amiri-Regular.ttf)} body{font-family:sans-serif;color:#263b4b;font-size:10pt}.ar,.ar-title{font-family:Amiri}.latin{font-family:sans-serif}
      h1{font-size:18pt} table{width:100%;border-collapse:collapse} td,th{border:0.4pt solid #aab8c5;padding:4pt}
      th{background:#e7eff5;color:#223f56;font-weight:bold} p{font-size:9pt}"""
    bytes_out=BytesIO()
    writer=pymupdf.DocumentWriter(bytes_out)
    pages=0
    try:
        for start in range(0,max(len(rows),1),16):
            lines=[row_html([display(row["data"].get(key)) for key,_,_ in fields],"td") for row in rows[start:start+16]]
            html=(f'<div dir="{direction}"><h1 class="{"ar-title" if language=="ar" else "latin"}">{escape(title)}</h1><p>{escape(metadata)}</p>'
                  f'<table style="max-width:{width}pt">{heading}{"".join(lines)}</table></div>')
            story=pymupdf.Story(html,user_css=css,archive=font)
            more=True
            while more:
                pages+=1
                if pages>125:
                    raise ValueError("pdf_page_limit")
                pen=writer.begin_page(media)
                more,_=story.place(pymupdf.Rect(32,34,media.width-32,media.height-42))
                story.draw(pen)
                writer.end_page()
    finally:
        writer.close()
    with pymupdf.open(stream=bytes_out.getvalue(),filetype="pdf") as doc:
        for number,page in enumerate(doc,1):
            page.insert_text((media.width-85,media.height-19),f"{number} / {pages}",fontsize=8,color=(.24,.34,.43))
        return doc.tobytes(garbage=3,deflate=True)
