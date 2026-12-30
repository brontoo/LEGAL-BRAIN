"""تصدير Excel من المسودّة: صيغٌ حقيقية لا قيم محسوبة سلفاً."""

import io
import os
import sys
from types import SimpleNamespace

import pytest

# studio/render.py needs 3.11+ (datetime.UTC); the interpreter running these
# tests locally may be older, in which case the module cannot even be imported.
if sys.version_info < (3, 11):
    pytest.skip("studio.render requires Python 3.11+", allow_module_level=True)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import load_workbook  # noqa: E402

from studio.render import _cell_value, make_xlsx  # noqa: E402


def blocks():
    return [
        SimpleNamespace(label="المقدمة", kind="paragraph", text="يلتزم الطرف الثاني بالسداد.", rows=[]),
        SimpleNamespace(label="جدول الأتعاب", kind="table", text="", rows=[
            ["البند", "القيمة"],
            ["الدفعة الأولى", "100,000"],
            ["الدفعة الثانية", "٥٠٬٠٠٠"],
        ]),
    ]


def test_numbers_are_normalised_from_arabic_digits():
    assert _cell_value("١٠٠٬٠٠٠") == 100000
    assert _cell_value("50%") == 0.5
    assert _cell_value("الدفعة الأولى") == "الدفعة الأولى"
    assert _cell_value("") is None


def test_workbook_has_a_sheet_per_table_and_a_summary():
    book = load_workbook(io.BytesIO(make_xlsx(blocks(), "عقد خدمات", "ar", "مسودة داخلية")))
    assert book.sheetnames[0] == "المستند"
    assert "جدول 1" in book.sheetnames
    assert "الملخص" in book.sheetnames
    assert book["المستند"].sheet_view.rightToLeft is True


def test_total_row_is_a_formula_not_a_number():
    book = load_workbook(io.BytesIO(make_xlsx(blocks(), "عقد خدمات", "ar", "")))
    sheet = book["جدول 1"]
    assert sheet.cell(row=4, column=1).value == "الإجمالي"
    assert sheet.cell(row=4, column=2).value == "=SUM(B2:B3)"
    assert isinstance(sheet.cell(row=2, column=2).value, float), "the amount is stored as a number"


def test_summary_counts_rows_by_formula():
    book = load_workbook(io.BytesIO(make_xlsx(blocks(), "عقد خدمات", "ar", "")))
    summary = book["الملخص"]
    assert summary.cell(row=2, column=1).value == "جدول 1"
    assert summary.cell(row=2, column=2).value.startswith("=COUNTA(")


def test_english_documents_get_english_sheet_names():
    book = load_workbook(io.BytesIO(make_xlsx(blocks(), "Service agreement", "en", "")))
    assert book.sheetnames[0] == "Document"
    assert "Summary" in book.sheetnames
