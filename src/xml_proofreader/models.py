"""Shared data types"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ErrorType = Literal[
    "grammar",
    "spelling",
    "punctuation",
    "capitalization",
    "clarity",
    "styleguide"
]

@dataclass(frozen=True)
class Issue:
    """One error, given as character offsets into the paragraph's text."""
    start: int
    end: int
    type: ErrorType
    correction: str
    reason: str = ""
