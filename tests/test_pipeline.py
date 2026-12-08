"""The whole pipeline with a fake AI: rules and AI errors end up in one file."""

import asyncio
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from openai import AsyncOpenAI

from xml_proofreader.llm import AIProofreader, Finding, Findings
from xml_proofreader.pipeline import proofread_file
from xml_proofreader.style_guide import load_style_guide

SAMPLES = Path(__file__).parent.parent / "samples"


class FakeResponses:
    """Pretends to be the model: flags "committe" and, again, "January, 2024"."""

    async def parse(self, **kwargs: Any) -> Any:
        findings = [
            Finding(
                paragraph=1,
                context="The committe has",
                text="committe",
                type="spelling",
                correction="committee",
                reason="Misspelled word",
            ),
            Finding(  # the rules also find this one; the rule's version wins
                paragraph=3,
                context="for January, 2024, and",
                text="January, 2024",
                type="punctuation",
                correction="January 2024",
                reason="Extra comma",
            ),
        ]
        return SimpleNamespace(output_parsed=Findings(errors=findings), usage=None)


class RecordingResponses:
    """Pretends to be the model: finds nothing, but records what it was sent."""

    def __init__(self) -> None:
        self.inputs: list[str] = []

    async def parse(self, **kwargs: Any) -> Any:
        self.inputs.append(kwargs["input"])
        return SimpleNamespace(output_parsed=Findings(errors=[]), usage=None)


def test_rules_and_ai_errors_are_merged(tmp_path: Path, tiny_guide: Path) -> None:
    src = tmp_path / "example_input.xml"
    shutil.copy(SAMPLES / "example_input.xml", src)
    guide = load_style_guide(tiny_guide)
    client = cast(AsyncOpenAI, SimpleNamespace(responses=FakeResponses()))
    ai = AIProofreader(guide.text, "en", client=client)

    result = asyncio.run(proofread_file(src, guide, "en", ai))

    assert result.by_source == {"rules": 3, "ai": 1}
    out = result.output.read_text(encoding="utf-8")
    assert (
        '<error type="spelling" correction="committee" reason="Misspelled word">'
        "committe</error>"
    ) in out
    assert '<error type="styleguide" correction="January 2024"' in out
    assert list(result.seconds) == ["parse", "rules", "AI", "annotate", "write"]


def test_paragraphs_with_cdata_are_not_sent_to_the_ai(
    tmp_path: Path, tiny_guide: Path
) -> None:
    src = tmp_path / "in.xml"
    src.write_bytes(
        b"<doc><p>Plain teh text.</p><p>Code <![CDATA[a < b]]> teh</p></doc>"
    )
    guide = load_style_guide(tiny_guide)
    fake = RecordingResponses()
    client = cast(AsyncOpenAI, SimpleNamespace(responses=fake))
    ai = AIProofreader(guide.text, "en", client=client)

    result = asyncio.run(proofread_file(src, guide, "en", ai))

    assert (result.paragraphs, result.checked) == (2, 1)
    sent = "".join(fake.inputs)
    assert "Plain teh text." in sent
    assert "a < b" not in sent
    assert result.output.read_bytes() == src.read_bytes()  # CDATA kept as it was
