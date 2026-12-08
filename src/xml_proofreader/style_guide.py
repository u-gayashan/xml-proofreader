"""Read the style guide (.docx) as plain text, for the rules and the AI prompt."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table

logger = logging.getLogger(__name__)


class StyleGuideError(Exception):
    """Raised when the style guide cannot be loaded."""


@dataclass(frozen=True)
class StyleGuide:
    text: str  # the rules as plain text, as sent to the AI
    sha256: str  # fingerprint of the text, to tell guide versions apart


def load_style_guide(path: str | Path) -> StyleGuide:
    """Read a .docx style guide: paragraphs and table rows, in document order."""
    path = Path(path)
    if not path.is_file():
        raise StyleGuideError(f"Style guide not found: {path}")
    if path.suffix.lower() != ".docx":
        raise StyleGuideError(f"Style guide must be a .docx file: {path}")

    try:
        doc = Document(str(path))
    except PackageNotFoundError as exc:
        raise StyleGuideError(f"Not a valid .docx file: {path}") from exc

    lines: list[str] = []
    for block in doc.iter_inner_content():  # paragraphs and tables, in order
        if isinstance(block, Table):
            for row in block.rows:  # one line per row: "cell | cell | cell"
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    lines.append(" | ".join(cells))
        elif text := block.text.strip():
            lines.append(text)

    text = "\n".join(lines)
    if not text:
        raise StyleGuideError(f"Style guide is empty: {path}")

    logger.info("Loaded style guide %s (%d words)", path.name, len(text.split()))
    return StyleGuide(text=text, sha256=hashlib.sha256(text.encode()).hexdigest())
