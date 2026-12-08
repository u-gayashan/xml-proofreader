"""Shared fixtures: the assignment's style guide, and a small stand-in for it."""

from pathlib import Path

import pytest
from docx import Document

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture(scope="session")
def guide_path() -> Path:
    """The assignment's style guide. It is git-ignored, so skip the test without it."""
    path = SAMPLES / "Style Guide.docx"
    if not path.is_file():
        pytest.skip("copy 'Style Guide.docx' from the assignment pack into samples/")
    return path


@pytest.fixture(scope="session")
def tiny_guide(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A three-rule style guide, so most tests run without the real one."""
    path = tmp_path_factory.mktemp("guide") / "tiny guide.docx"
    doc = Document()
    doc.add_paragraph("Dates: there is no comma between the month and the year.")
    doc.add_paragraph("Money: spell out million, billion, etc.")
    doc.add_paragraph("Hyphens: publicly owned, not publicly-owned.")
    doc.save(str(path))
    return path
