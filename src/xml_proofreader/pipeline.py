"""Proofread one XML file: rules + AI -> <error> tags -> INPUT.corrected.xml."""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from xml_proofreader.injector import has_cdata, inject_errors, paragraph_text
from xml_proofreader.llm import AIProofreader
from xml_proofreader.metrics import Stopwatch
from xml_proofreader.rules import active_rules, check
from xml_proofreader.style_guide import StyleGuide
from xml_proofreader.xml_io import find_paragraphs, load_xml, output_path, save_xml

logger = logging.getLogger(__name__)


@dataclass
class Result:
    """What one run did, for the summary log."""

    output: Path
    paragraphs: int = 0  # <p> elements in the file
    checked: int = 0  # paragraphs that had text to proofread
    by_type: Counter[str] = field(default_factory=Counter)  # errors added, by type
    by_source: Counter[str] = field(default_factory=Counter)  # "rules" or "ai"
    seconds: dict[str, float] = field(default_factory=dict)  # wall time per stage


async def proofread_file(
    input_path: Path,
    guide: StyleGuide,
    lang: str,
    ai: AIProofreader | None,
    use_rules: bool = True,
) -> Result:
    """Proofread every <p> and write the corrected file next to the input."""
    timer = Stopwatch()
    result = Result(output=output_path(input_path))

    with timer("parse"):
        doc = load_xml(input_path)
        paragraphs = find_paragraphs(doc)
        texts = [_text_to_check(n, p) for n, p in enumerate(paragraphs, 1)]
    result.paragraphs = len(paragraphs)
    result.checked = sum(1 for text in texts if text.strip())

    with timer("rules"):
        rules = active_rules(guide.text, lang) if use_rules else []
        rule_issues = [check(text, rules) for text in texts]
    logger.info(
        "%d paragraphs, %d with text to check; %d style rules apply",
        result.paragraphs,
        result.checked,
        len(rules),
    )

    if ai is not None:
        with timer("AI"):
            ai_issues = await ai.proofread(texts)
    else:
        ai_issues = [[] for _ in texts]

    with timer("annotate"):
        for p, from_rules, from_ai in zip(
            paragraphs, rule_issues, ai_issues, strict=True
        ):
            applied = inject_errors(p, from_rules + from_ai)  # rules first: they win
            result.by_type.update(issue.type for issue in applied)
            result.by_source.update(
                "rules" if issue in from_rules else "ai" for issue in applied
            )

    with timer("write"):
        save_xml(doc, result.output)
    result.seconds = timer.seconds
    return result


def _text_to_check(number: int, p: etree._Element) -> str:
    """The paragraph's text, or "" if it cannot take <error> tags (CDATA inside)."""
    if has_cdata(p):
        logger.warning("Paragraph %d contains CDATA: left unchanged", number)
        return ""
    return paragraph_text(p)
