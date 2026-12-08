"""
Read and write to XML files without changing anything.

lxml re-writes the root element. Everything before it is copied byte-for-byte from the original file.

Eg:- The <?xml ... ?> line, DOCTYPE, top-level comments and after it  trailing comments, the final new line.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

logger = logging.getLogger(__name__)

#Everything that may come before the root element.
_PROLOG = re.compile(
    rb"""
    (?:
        \xef\xbb\xbf                  #byte order mark: https://stackoverflow.com/questions/18664712/split-function-add-xef-xbb-xbf-n-to-my-list
        | \s                          # whitespace
        | <\?.*?\?>                   # <?xml ...?> and other processing instructions
        | <!--.*?-->                  # comments
        | <!DOCTYPE                   # DOCTYPE, with an optional [internal subset]
            (?: "[^"]*" | '[^']*' | [^>"'\[]
                | \[ (?: "[^"]*" | '[^']*' | <!--.*?--> | <(?!!--) | [^\]"'<] )* \]
            )*
            >
    )*
    """,
    re.DOTALL | re.VERBOSE
)

class XmlError(Exception):
    """Raised when the XML file can't be read or written on"""

@dataclass
class XmlDocument:
    root: etree._Element
    encoding: str 
    prolog: bytes # bytes before the root element, written back as it is.
    epilog: bytes # bytes after the root element, wrtienn back to it as it is.
    crlf: bool # True if the file uses Windiws line endings

def load_xml(path: str | Path) -> XmlDocument:
    """ Parse an XML file, keeping CDATA, comments, namespaces and whitespace"""
    path = Path(path)
    if not path.is_file():
        raise XmlError(f"XML file not found: {path}")
    raw = path.read_bytes()

    #strip_cdata=False keeps <![CDATA[...]]> sections. lxml's defaults keep
    # comments and whitespace, and never load external entities.
    parser = etree.XMLParser(strip_cdata=False)

    try:
        root = etree.fromstring(raw, parser)
    except etree.XMLSyntaxError as exc:
        raise XmlError(f"Invalid XML in {path}: {exc}") from exc

    start, end = _root_bounds(raw, root)
    if start < 0:
        raise XmlError(f"Unsupported encoding or layout in {path} (use UTF-8)")

    logger.info("Loaded %s", path)
    return XmlDocument(
        root=root,
        encoding=root.getroottree().docinfo.encoding or "UTF-8",
        prolog=raw[:start],
        epilog=raw[end:],
        crlf=b"\r\n" in raw,
    )
def _root_bounds(raw: bytes, root: etree._Element) -> tuple[int, int]:
    """Byte offests where the root element starts and ends, or (-1, -1)."""
    match = _PROLOG.match(raw)
    start = match.end() if match else 0

    # Walk back over trailing whitespace, comments and processing instructions.
    end = len(raw.rstrip())
    while raw.endswith((b"-->", b"?>"), 0, end):
        opener = b"<!--" if raw.endswith(b"-->", 0, end) else b"<?"
        end = len(raw[: raw.rindex(opener, 0, end)].rstrip())

    # safety check: The root tag must sit exactly at `start`
    name = etree.QName(root).localname
    if root.prefix:
        name = f"{root.prefix}:{name}"
    if raw.startswith(f"<{name}".encode(), start) and raw.endswith(b">", 0, end):
        return start, end
    return -1, -1

def find_paragraphs(doc: XmlDocument) -> list[etree._Element]:
    """All <p> elements (in any namespace), in document order, nested ones included."""
    return list(doc.root.iter("{*}p"))

def output_path(input_path: str | Path) -> Path:
    """ samples/input.xml -> samples/input.corrected.xml"""
    return Path(input_path).with_suffix(".corrected.xml")

def save_xml(doc: XmlDocument, path: str | Path) -> Path:
    """Write the document, copying the original prolog and epilog unchanged"""
    path = Path(path)
    body = etree.tostring(doc.root, encoding=doc.encoding, xml_declaration=False)
    if doc.crlf: # the parser turns \r\n into \n, so put them back
        body = body.replace(b"\n", b"\r\n")
    try:
        path.write_bytes(doc.prolog + body + doc.epilog)
    except OSError as exc:
        raise XmlError(f"Could not write {path}: {exc}") from exc
    logger.info("Wrote %s", path)
    return path