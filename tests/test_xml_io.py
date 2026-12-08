from pathlib import Path

import pytest

from xml_proofreader.xml_io import (
    XmlError,
    find_paragraphs,
    load_xml,
    output_path,
    save_xml,
)

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.mark.parametrize("name", ["example_input.xml", "sample_input.xml"])
def test_roundtrip_is_byte_identical(name: str, tmp_path: Path) -> None:
    src = SAMPLES / name
    out = save_xml(load_xml(src), tmp_path / name)
    assert out.read_bytes() == src.read_bytes()


def test_keeps_comments_cdata_doctype_and_crlf(tmp_path: Path) -> None:
    raw = (
        b"<?xml version='1.0' encoding='UTF-8'?>\r\n"
        b"<!DOCTYPE doc>\r\n"
        b"<!-- top comment -->\r\n"
        b'<doc xmlns:m="urn:m">\r\n'
        b'  <m:x a="1"/>\r\n'
        b"  <code><![CDATA[if a < b]]></code>\r\n"
        b"  <?pi data?>\r\n"
        b"</doc>\r\n"
        b"<!-- end comment -->\r\n"
    )
    src = tmp_path / "in.xml"
    src.write_bytes(raw)
    out = save_xml(load_xml(src), tmp_path / "out.xml")
    assert out.read_bytes() == raw


def test_finds_nested_and_namespaced_paragraphs(tmp_path: Path) -> None:
    src = tmp_path / "in.xml"
    src.write_bytes(
        b'<doc xmlns="urn:x"><p>one <note><p>two</p></note></p><p>three</p></doc>'
    )
    texts = [p.text for p in find_paragraphs(load_xml(src))]
    assert texts == ["one ", "two", "three"]


def test_sample_has_14_paragraphs() -> None:
    assert len(find_paragraphs(load_xml(SAMPLES / "sample_input.xml"))) == 14


def test_output_path() -> None:
    assert output_path("samples/input.xml") == Path("samples/input.corrected.xml")


def test_invalid_xml_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.xml"
    bad.write_bytes(b"<doc><p>not closed</doc>")
    with pytest.raises(XmlError, match="Invalid XML"):
        load_xml(bad)


def test_missing_file_raises() -> None:
    with pytest.raises(XmlError, match="not found"):
        load_xml("does_not_exist.xml")
