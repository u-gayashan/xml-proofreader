"""Tests for the AI step. They use a fake OpenAI client, so no API key is needed."""

import asyncio
from types import SimpleNamespace
from typing import Any, cast

import openai
from openai import AsyncOpenAI

from xml_proofreader.llm import (
    AIProofreader,
    Finding,
    Findings,
    build_instructions,
    locate,
)


class FakeResponses:
    """Stands in for client.responses: returns canned findings, records calls."""

    def __init__(self, replies: list[list[Finding] | Exception]) -> None:
        self.replies = replies
        self.calls: list[dict[str, Any]] = []

    async def parse(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        usage = SimpleNamespace(
            input_tokens=1000,
            output_tokens=50,
            input_tokens_details=SimpleNamespace(cached_tokens=900),
        )
        return SimpleNamespace(output_parsed=Findings(errors=reply), usage=usage)


def finding(paragraph: int, context: str, text: str, correction: str) -> Finding:
    return Finding(
        paragraph=paragraph,
        context=context,
        text=text,
        type="spelling",
        correction=correction,
        reason="Test reason",
    )


def test_locate_matches_whole_words_only() -> None:
    text = "The credits and its limits"
    assert locate(text, "its", "and its limits", []) == (16, 19)


def test_locate_uses_context_to_pick_a_repeated_word() -> None:
    text = "better then before, and more then companies"
    second = text.rindex("then")
    assert locate(text, "then", "more then companies", []) == (second, second + 4)


def test_locate_skips_taken_spans_forgives_case_and_gives_up() -> None:
    assert locate("then and then", "then", "", [(0, 4)]) == (9, 13)
    assert locate("Its important", "its", "its important", []) == (0, 3)
    assert locate("nothing here", "missing", "", []) is None


def test_proofread_maps_findings_back_to_each_paragraph() -> None:
    texts = ["The committe met.", "   ", "Call john today."]
    fake = FakeResponses(
        [
            [
                finding(1, "The committe met", "committe", "committee"),
                finding(2, "Call john today", "john", "John"),
                finding(2, "not in the text", "zebra", "Zebra"),  # dropped
            ]
        ]
    )
    client = cast(AsyncOpenAI, SimpleNamespace(responses=fake))
    ai = AIProofreader("THE STYLE GUIDE", "en", client=client)

    results = asyncio.run(ai.proofread(texts))

    found = [
        [(text[i.start : i.end], i.correction) for i in issues]
        for text, issues in zip(texts, results, strict=True)
    ]
    assert found == [[("committe", "committee")], [], [("john", "John")]]
    call = fake.calls[0]
    assert call["text_format"] is Findings
    assert call["store"] is False
    assert "THE STYLE GUIDE" in call["instructions"]
    assert ai.usage["requests"] == 1
    assert ai.usage["cached_tokens"] == 900


def test_a_failed_batch_is_skipped_and_the_rest_continue() -> None:
    fake = FakeResponses(
        [openai.OpenAIError("network down"), [finding(1, "teh two", "teh", "the")]]
    )
    client = cast(AsyncOpenAI, SimpleNamespace(responses=fake))
    ai = AIProofreader("guide", "en", batch_size=1, concurrency=1, client=client)

    results = asyncio.run(ai.proofread(["teh one", "teh two"]))

    assert results[0] == []
    assert [(i.start, i.end, i.correction) for i in results[1]] == [(0, 3, "the")]
    assert ai.usage["failed_batches"] == 1


def test_instructions_follow_the_language() -> None:
    assert "American English" in build_instructions("guide", "en")
    assert "this variety's spelling" in build_instructions("guide", "en-GB")
    french = build_instructions("guide", "fr")
    assert "written for English: apply only the rules that make sense" in french
    assert "own conventions" in build_instructions("guide", "enm")  # not English


def test_instructions_are_not_indented() -> None:
    prompt = build_instructions("THE GUIDE", "en")
    assert prompt.startswith("You are an expert proofreader")
    assert "\n    " not in prompt  # textwrap.dedent removed the code's indentation
    assert "<style_guide>\nTHE GUIDE\n</style_guide>" in prompt
