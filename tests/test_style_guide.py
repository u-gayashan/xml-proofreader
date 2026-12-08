from pathlib import Path

import pytest

from xml_proofreader.style_guide import StyleGuideError, load_style_guide

SAMPLES = Path(__file__).parent.parent / "Samples"

def test_loads_sample_style_guide() -> None:
    guide = load_style_guide(SAMPLES / "Style Guide.docx")
    assert "January 2022" in guide.text
    assert "acknowledgment" in guide.text
    assert len(guide.sha256) == 64

def test_missing_file_raises() -> None:
    with pytest.raises(StyleGuideError, match="not found"):
        load_style_guide("does_not_exist.docx")

def test_not_a_real_docx_raises(tmp_path: Path) -> None:
    fake = tmp_path / "fake.docx"
    fake.write_text("this is not a docx")
    with pytest.raises(StyleGuideError, match="Not a valid"):
        load_style_guide(fake)