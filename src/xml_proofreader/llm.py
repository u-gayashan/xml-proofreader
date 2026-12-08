"""Proofread paragraphs with an OpenAI model and turn its answers into Issues.

- The model must answer in the `Findings` schema (structured output), so every
  response parses.
- Several paragraphs go in one request, and requests run in parallel.
- The instructions and the style guide are identical in every request, so
  OpenAI caches them after the first call.
- The model quotes the wrong text instead of giving character positions, which
  models get wrong; `locate` finds the exact position in code.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import textwrap
from collections import Counter

import openai
from openai import AsyncOpenAI
from openai.types.responses import ParsedResponse
from openai.types.shared import ReasoningEffort
from pydantic import BaseModel, Field

from xml_proofreader.models import ErrorType, Issue

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gpt-6-luna"


class Finding(BaseModel):
    """One error, as the model reports it."""

    paragraph: int = Field(description="The id of the paragraph")
    context: str = Field(
        description="The error plus 2-4 words around it, copied exactly"
    )
    text: str = Field(
        description="The exact characters to mark, copied exactly from the paragraph"
    )
    type: ErrorType
    correction: str = Field(description="The corrected replacement for text")
    reason: str = Field(description="Why it is wrong, in under 12 words")


class Findings(BaseModel):
    errors: list[Finding]


class ProofreadError(Exception):
    """A problem that stops the whole run, like a bad API key or a wrong model name."""


# The system prompt. {lang}, {language_note} and {style_guide} are filled in;
# doubled braces are literal JSON braces.
_INSTRUCTIONS = textwrap.dedent(
    """\
    You are an expert proofreader and copy editor. You receive paragraphs as a JSON
    list of {{"id", "text"}} objects. Find every error in every paragraph.

    Language: {lang}. {language_note}

    Error types:
    - grammar: agreement, verb forms, articles, pronouns, word forms
    - spelling: misspellings and confused words (then/than, there/their, affect/effect)
    - punctuation: commas, apostrophes (its/it's, possessives), hyphens, missing marks
    - capitalization: proper nouns, days, months, sentence starts
    - clarity: redundant, wordy or unclear phrasing (give a concise rewrite)
    - styleguide: anything that breaks a rule written in the house style guide below

    For each error:
    - paragraph: the id of the paragraph.
    - context: the error plus 2-4 words around it, copied character for character.
    - text: the exact characters to mark, copied character for character. Keep it
      short, usually one word or a short phrase. If something is missing (a comma, a
      word), mark the word next to the gap and put the fix in the correction.
    - correction: the corrected replacement for text.
    - reason: why it is wrong, in under 12 words, in the language of the text. For
      styleguide errors, name the rule.

    Rules:
    - Errors must not overlap. Report each problem once, with its most specific type.
    - Use the styleguide type whenever a rule in the style guide covers the problem,
      and only then: never cite a rule that the style guide does not contain.
    - Do not report correct text, or preferences the style guide does not state.
    - Never edit quoted material, or the names of laws, cases or published works.
    - Do not flag straight quotes or apostrophes. In corrections, write quotes and
      apostrophes curly (’ “ ”), as the style guide asks.
    - A paragraph without errors gets no entries.

    Example input:
    [{{"id": 1, "text": "My name is john and we earned $2,000,000 in January, 2024."}}]
    Example errors:
    {{"paragraph": 1, "context": "name is john and", "text": "john", "type": "capitalization", "correction": "John", "reason": "Capitalize proper nouns"}}
    {{"paragraph": 1, "context": "earned $2,000,000 in", "text": "$2,000,000", "type": "styleguide", "correction": "$2 million", "reason": "Spell out million, billion, etc."}}
    {{"paragraph": 1, "context": "in January, 2024.", "text": "January, 2024", "type": "styleguide", "correction": "January 2024", "reason": "No comma between month and year"}}

    House style guide:
    <style_guide>
    {style_guide}
    </style_guide>
    """
)


def build_instructions(style_guide: str, lang: str) -> str:
    """The system prompt: the same for every request, so OpenAI caches it."""
    code = lang.lower()
    if code in ("en", "en-us"):
        language_note = "Use American English, as the style guide does."
    elif code.startswith("en-"):
        language_note = (
            "Use this variety's spelling, except where the style guide says otherwise."
        )
    else:
        language_note = (
            "Use this language's own conventions. The style guide is written for "
            "English: apply only the rules that make sense in this language."
        )
    return _INSTRUCTIONS.format(
        lang=lang, language_note=language_note, style_guide=style_guide
    )


def _whole_word(text: str, start: int, end: int) -> bool:
    """False if the match starts or ends in the middle of a word."""
    cuts_start = start > 0 and text[start - 1].isalnum() and text[start].isalnum()
    cuts_end = end < len(text) and text[end].isalnum() and text[end - 1].isalnum()
    return not (cuts_start or cuts_end)


def locate(
    text: str, quote: str, context: str, taken: list[tuple[int, int]]
) -> tuple[int, int] | None:
    """Find where the quoted error sits in `text`, as (start, end).

    Only whole-word matches count ("its" never matches inside "credits"). The
    context picks between repeated words, and spans already taken are skipped.
    """
    if not quote:
        return None
    free: list[int] = []
    for flags in (0, re.IGNORECASE):  # exact case first and then forgive case slips
        for m in re.finditer(f"(?={re.escape(quote)})", text, flags):
            start, end = m.start(), m.start() + len(quote)
            overlaps = any(start < b and a < end for a, b in taken)
            if _whole_word(text, start, end) and not overlaps:
                free.append(start)

        if free:
            break
    if not free:
        return None

    if quote in context:  # prefer the occurrence inside the quoted context
        offset = context.index(quote)
        for m in re.finditer(re.escape(context), text):
            if m.start() + offset in free:
                return m.start() + offset, m.start() + offset + len(quote)
    return free[0], free[0] + len(quote)


class AIProofreader:
    """Sends paragraphs to OpenAI in parallel batches and returns Issues."""

    def __init__(
        self,
        style_guide: str,
        lang: str,
        *,
        model: str = DEFAULT_MODEL,
        reasoning: ReasoningEffort = "low",
        batch_size: int = 5,
        concurrency: int = 8,
        client: AsyncOpenAI | None = None,
    ) -> None:
        self.instructions = build_instructions(style_guide, lang)
        self.cache_key = hashlib.sha256(self.instructions.encode()).hexdigest()[:32]
        self.model = model
        self.reasoning = reasoning
        self.batch_size = batch_size
        self.concurrency = concurrency
        # The SDK retries rate limits, timeouts and server errors with backoff.
        self.client = client or AsyncOpenAI(max_retries=3, timeout=120)
        self.usage: Counter[str] = Counter()

    async def proofread(self, texts: list[str]) -> list[list[Issue]]:
        """Return the issues for each text, in the same order as `texts`."""
        results: list[list[Issue]] = [[] for _ in texts]
        todo = [i for i, text in enumerate(texts) if text.strip()]
        batches = [
            todo[i : i + self.batch_size] for i in range(0, len(todo), self.batch_size)
        ]
        semaphore = asyncio.Semaphore(self.concurrency)

        async def run(batch: list[int]) -> None:
            async with semaphore:
                findings = await self._ask([texts[i] for i in batch])
            for finding in findings:
                if 1 <= finding.paragraph <= len(batch):
                    index = batch[finding.paragraph - 1]
                    issue = self._to_issue(finding, texts[index], results[index])
                    if issue is not None:
                        results[index].append(issue)

        await asyncio.gather(*(run(batch) for batch in batches))
        return results

    async def _ask(self, texts: list[str]) -> list[Finding]:
        """One request for one batch. A failed batch is logged and skipped."""
        paragraphs = [{"id": n, "text": text} for n, text in enumerate(texts, 1)]
        try:
            response: ParsedResponse[Findings] = await self.client.responses.parse(
                model=self.model,
                instructions=self.instructions,
                input=json.dumps(paragraphs, ensure_ascii=False),
                text_format=Findings,
                reasoning={"effort": self.reasoning},
                prompt_cache_key=self.cache_key,
                store=False,  # don't keep documents on OpenAI's side
            )
        except (
            openai.AuthenticationError,
            openai.PermissionDeniedError,
            openai.NotFoundError,
            openai.BadRequestError,
        ) as exc:
            raise ProofreadError(f"OpenAI rejected the request: {exc}") from exc
        except (openai.OpenAIError, ValueError) as exc:
            self.usage["failed_batches"] += 1
            logger.error("AI request failed for %d paragraphs: %s", len(texts), exc)
            return []

        self.usage["requests"] += 1
        if response.usage is not None:
            self.usage["input_tokens"] += response.usage.input_tokens
            self.usage["cached_tokens"] += (
                response.usage.input_tokens_details.cached_tokens
            )
            self.usage["output_tokens"] += response.usage.output_tokens
        if response.output_parsed is None:  # refusal or cut-off answer
            self.usage["failed_batches"] += 1
            logger.error("AI gave no usable answer for %d paragraphs", len(texts))
            return []
        return response.output_parsed.errors

    @staticmethod
    def _to_issue(finding: Finding, text: str, taken: list[Issue]) -> Issue | None:
        """Turn a finding into an Issue with exact offsets, or None to drop it."""
        if finding.correction == finding.text:
            return None
        spans = [(issue.start, issue.end) for issue in taken]
        span = locate(text, finding.text, finding.context, spans)
        if span is None:
            logger.warning("AI quoted text not found in paragraph: %r", finding.text)
            return None
        return Issue(*span, finding.type, finding.correction, finding.reason.strip())
