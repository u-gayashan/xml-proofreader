from pathlib import Path
from typing import cast

from lxml import etree

from xml_proofreader.injector import inject_errors, paragraph_text
from xml_proofreader.models import ErrorType, Issue
from xml_proofreader.xml_io import find_paragraphs, load_xml, save_xml

SAMPLES = Path(__file__).parent.parent / "samples"


def issue(
    text: str, wrong: str, type_: ErrorType, correction: str, reason: str = ""
) -> Issue:
    """An Issue for the first place `wrong` appears in `text`."""
    start = text.index(wrong)
    return Issue(start, start + len(wrong), type_, correction, reason)


def errors_in(expected_p: etree._Element) -> list[Issue]:
    """Turn the <error> tags of an expected paragraph back into Issues."""
    issues = []
    offset = len(expected_p.text or "")
    for err in expected_p:
        length = len(err.text or "")
        issues.append(
            Issue(
                start=offset,
                end=offset + length,
                type=cast(ErrorType, err.get("type")),
                correction=err.get("correction", ""),
                reason=err.get("reason", ""),
            )
        )
        offset += length + len(err.tail or "")
    return issues


def test_reproduces_example_output_exactly(tmp_path: Path) -> None:
    """Apply the errors listed in example_output.xml to example_input.xml and
    check that the result is the same file, byte for byte."""
    doc = load_xml(SAMPLES / "example_input.xml")
    expected = load_xml(SAMPLES / "example_output.xml")
    pairs = zip(find_paragraphs(doc), find_paragraphs(expected), strict=True)
    for p, expected_p in pairs:
        inject_errors(p, errors_in(expected_p))

    out = save_xml(doc, tmp_path / "out.xml")
    assert out.read_bytes() == (SAMPLES / "example_output.xml").read_bytes()


def test_errors_inside_and_after_inline_tags() -> None:
    p = etree.fromstring("<p>Hello <b>wrold</b> and teh end.</p>")
    text = paragraph_text(p)
    issues = [
        issue(text, "wrold", "spelling", "world"),
        issue(text, "teh", "spelling", "the"),
    ]
    assert inject_errors(p, issues) == issues
    assert etree.tostring(p) == (
        b'<p>Hello <b><error type="spelling" correction="world">wrold</error></b>'
        b' and <error type="spelling" correction="the">teh</error> end.</p>'
    )
    assert paragraph_text(p) == text  # not a single character changed


def test_skips_issues_that_cross_a_tag_or_overlap() -> None:
    p = etree.fromstring("<p>I live in new <b>york</b> city</p>")
    before = etree.tostring(p)
    crossing = issue(paragraph_text(p), "new york", "capitalization", "New York")
    assert inject_errors(p, [crossing]) == []
    assert etree.tostring(p) == before

    p = etree.fromstring("<p>Since January, 2024</p>")
    text = paragraph_text(p)
    date = issue(text, "January, 2024", "styleguide", "January 2024", "No comma")
    overlapping = issue(text, "2024", "spelling", "2025")
    assert inject_errors(p, [date, overlapping]) == [date]


def test_nested_paragraphs_are_proofread_separately() -> None:
    outer = etree.fromstring("<p>Outer <note><p>inner txt</p></note> more txt</p>")
    inner = outer.find(".//p")
    assert inner is not None
    assert paragraph_text(outer) == "Outer  more txt"
    assert paragraph_text(inner) == "inner txt"

    text = paragraph_text(outer)
    inject_errors(outer, [issue(text, "txt", "spelling", "text")])
    assert etree.tostring(outer) == (
        b"<p>Outer <note><p>inner txt</p></note> more "
        b'<error type="spelling" correction="text">txt</error></p>'
    )


def test_no_namespace_noise_in_default_namespace_documents() -> None:
    root = etree.fromstring('<doc xmlns="urn:x"><p>teh cat</p></doc>')
    p = root[0]
    inject_errors(p, [issue(paragraph_text(p), "teh", "spelling", "the")])
    assert etree.tostring(root) == (
        b'<doc xmlns="urn:x"><p><error type="spelling" correction="the">teh</error>'
        b" cat</p></doc>"
    )


def test_characters_xml_cannot_hold_are_dropped_from_attributes() -> None:
    p = etree.fromstring("<p>teh cat</p>")
    inject_errors(p, [Issue(0, 3, "spelling", "the\x00\x0b", "Typo\x1f")])
    assert etree.tostring(p) == (
        b'<p><error type="spelling" correction="the" reason="Typo">teh</error> cat</p>'
    )


def test_paragraph_with_cdata_is_left_alone() -> None:
    parser = etree.XMLParser(strip_cdata=False)
    p = etree.fromstring("<p>teh <code><![CDATA[a < b]]></code></p>", parser)
    before = etree.tostring(p)
    assert inject_errors(p, [Issue(0, 3, "spelling", "the")]) == []
    assert etree.tostring(p) == before
