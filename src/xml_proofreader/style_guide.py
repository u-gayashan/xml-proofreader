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
    """Raised when the style guide cannot be loaded"""

@dataclass(frozen=True)
class StyleGuide:
    text: str # The rules as plain text, and sent to the AI
    sha256: str # Fingerprint of the rules, used later to caching

def load_style_guide(path: str | Path) -> StyleGuide:
    """Reading a docx style guide and return its text while keeping the document order and clarifty of it"""
    path = Path(path)
    if not path.is_file():
        raise StyleGuideError(f"Style guide not found: {path}")
    if path.suffix.lower() != ".docx":
        raise StyleGuideError("Style guide must be a .docx file: {path}")

    try:
        doc = Document(str(path))
    except PackageNotFoundError as exc:
        raise StyleGuideError(f"Not a valid .docx file: {path}") from exc
    
    lines: list[str] = []
    for block in doc.iter_inner_content(): # paragraph and tables in order
        if isinstance(block, Table):
            for row in block.rows:
                cells = [cell.text.strip for cell in row.cells]
                if any(cells):
                    lines.append(" | ".join(cells))
        elif text := block.text.strip():
            lines.append(text)

    text = "\n".join(lines)
    if not text:
        raise StyleGuideError(f"Style guide is empty: {path}")

    logger.info("Loaded style guide %s (%d words)", path.name, len(text.split()))
    return StyleGuide(text=text, sha256=hashlib.sha256(text.encode()).hexdigest())