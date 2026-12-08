"""Wrap errors in <error> tags without changing a single character of text.

A <p> can contain inline tags (<b>, <i>, ...), so its text is split across
several lxml "segments": an element's .text or .tail. An <error> tag can only
wrap text that sits inside one segment, so errors that cross a tag are skipped.
"""

from __future__ import annotations

import copy
import logging
import re

from lxml import etree

from xml_proofreader.models import Issue

logger = logging.getLogger(__name__)

Segment = tuple[etree._Element, str]  # (node, "text" or "tail")

# Characters XML 1.0 cannot hold. lxml refuses them in attribute values.
_NOT_XML = re.compile("[^\t\n\r\x20-퟿-�\U00010000-\U0010ffff]")


def _segments(el: etree._Element) -> list[Segment]:
    """The text pieces that belong to `el`, in document order.

    Nested <p> elements are proofread on their own, so their content is skipped
    (their tail still belongs to `el`). Comment and PI content is not text.
    """
    out: list[Segment] = [(el, "text")]
    for child in el:
        if isinstance(child.tag, str) and etree.QName(child).localname != "p":
            out.extend(_segments(child))
        out.append((child, "tail"))
    return out


def paragraph_text(p: etree._Element) -> str:
    """The paragraph's own text, which is what gets proofread."""
    return "".join(getattr(node, kind) or "" for node, kind in _segments(p))


def has_cdata(p: etree._Element) -> bool:
    """True if the paragraph holds a CDATA section.

    <error> tags cannot go inside CDATA, and rewriting the text around it would
    turn the CDATA into plain text, so such paragraphs are left as they are.
    """
    return b"<![CDATA[" in etree.tostring(p, with_tail=False)


def inject_errors(p: etree._Element, issues: list[Issue]) -> list[Issue]:
    """Wrap each issue's text in an <error> tag and return the issues applied.

    Issues are applied in list order (put higher-priority ones first). An issue
    is skipped if it overlaps one already applied, crosses a tag or falls outside
    the text. Afterwards the text is compared with the original, and the
    paragraph is restored if even one character changed.
    """
    if not issues:
        return []
    if has_cdata(p):
        logger.warning("Skipped a paragraph that contains CDATA")
        return []

    segments = _segments(p)
    values = [getattr(node, kind) or "" for node, kind in segments]
    starts = [sum(len(v) for v in values[:i]) for i in range(len(values))]
    text_len = sum(len(v) for v in values)
    original = "".join(p.itertext())
    backup = copy.deepcopy(p)
    applied: list[Issue] = []
    groups: dict[int, list[Issue]] = {}
    for issue in issues:
        if not 0 <= issue.start < issue.end <= text_len:
            logger.warning("Skipped issue outside the text: %s", issue)
            continue
        if any(issue.start < a.end and a.start < issue.end for a in applied):
            logger.debug("Skipped overlapping issue: %s", issue)
            continue
        index = _segment_of(issue, starts, values)
        if index is None:
            logger.warning("Skipped issue that crosses a tag: %s", issue)
            continue
        applied.append(issue)
        groups.setdefault(index, []).append(issue)

    default_ns = p.nsmap.get(None)  # keep <error> in the default namespace, if any
    tag = f"{{{default_ns}}}error" if default_ns else "error"
    for index, group in groups.items():
        node, kind = segments[index]
        group.sort(key=lambda issue: issue.start)
        _wrap(p, tag, node, kind, values[index], starts[index], group)
    if "".join(p.itertext()) != original:
        p.text = backup.text
        p[:] = list(backup)
        logger.error("Text changed while adding <error> tags: paragraph restored")
        return []
    return sorted(applied, key=lambda issue: issue.start)


def _segment_of(issue: Issue, starts: list[int], values: list[str]) -> int | None:
    """Index of the segment that fully contains the issue, or None."""
    for i, value in enumerate(values):
        if starts[i] <= issue.start < starts[i] + len(value):
            return i if issue.end <= starts[i] + len(value) else None
    return None


def _wrap(
    p: etree._Element,
    tag: str,
    node: etree._Element,
    kind: str,
    value: str,
    offset: int,
    group: list[Issue],
) -> None:
    """Split one text segment around its issues and insert the <error> elements."""
    errors: list[etree._Element] = []
    for i, issue in enumerate(group):
        attrib = {"type": issue.type, "correction": _NOT_XML.sub("", issue.correction)}
        if reason := _NOT_XML.sub("", issue.reason):
            attrib["reason"] = reason
        el = p.makeelement(tag, attrib)
        el.text = value[issue.start - offset : issue.end - offset]
        next_start = group[i + 1].start - offset if i + 1 < len(group) else len(value)
        el.tail = value[issue.end - offset : next_start] or None
        errors.append(el)

    before = value[: group[0].start - offset] or None
    if kind == "text":  # the errors become the first children of `node`
        node.text = before
        for i, el in enumerate(errors):
            node.insert(i, el)
    else:  # the errors go right after `node`, inside its parent
        node.tail = before
        parent = node.getparent()
        assert parent is not None  # a tail segment always has a parent here
        position = parent.index(node) + 1
        for i, el in enumerate(errors):
            parent.insert(position + i, el)
