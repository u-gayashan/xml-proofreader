from pathlib import Path

import pytest
from docx import Document

from xml_proofreader.style_guide import StyleGuideError, load_style_guide


def test_loads_sample_style_guide(guide_path: Path) -> None:
    guide = load_style_guide(guide_path)
    assert "January 2022" in guide.text
    assert "acknowledgment" in guide.text
    assert len(guide.sha256) == 64


def test_reads_tables_row_by_row(tmp_path: Path) -> None:
    path = tmp_path / "table.docx"
    doc = Document()
    doc.add_paragraph("Preferred words:")
    table = doc.add_table(rows=2, cols=2)  # the second row stays empty
    table.cell(0, 0).text = "judgment"
    table.cell(0, 1).text = "not judgement"
    doc.add_paragraph("End of list.")
    doc.save(str(path))

    text = load_style_guide(path).text
    assert text == "Preferred words:\njudgment | not judgement\nEnd of list."


def test_missing_file_raises() -> None:
    with pytest.raises(StyleGuideError, match="not found"):
        load_style_guide("does_not_exist.docx")


def test_other_file_types_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "guide.txt"
    path.write_text("rules")
    with pytest.raises(StyleGuideError, match=r"must be a \.docx file: .*guide\.txt"):
        load_style_guide(path)


def test_not_a_real_docx_raises(tmp_path: Path) -> None:
    fake = tmp_path / "fake.docx"
    fake.write_text("this is not a docx")
    with pytest.raises(StyleGuideError, match="Not a valid"):
        load_style_guide(fake)
