"""Command line: xml-proofreader INPUT.xml --lang en --style-guide guide.docx"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from pathlib import Path
from typing import Annotated, Literal

import openai
import typer
from dotenv import load_dotenv

from xml_proofreader.llm import DEFAULT_MODEL, AIProofreader, ProofreadError
from xml_proofreader.metrics import peak_memory_mib
from xml_proofreader.pipeline import Result, proofread_file
from xml_proofreader.style_guide import StyleGuideError, load_style_guide
from xml_proofreader.xml_io import XmlError

app = typer.Typer(add_completion=False)
logger = logging.getLogger("xml_proofreader")

Effort = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"]
_BCP47 = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")  # en, en-GB, zh-Hant-TW


@app.command()
def main(
    input_xml: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, help="The XML file to proofread."),
    ],
    lang: Annotated[
        str, typer.Option(help="Language as a BCP-47 tag, e.g. en, en-GB, fr.")
    ],
    style_guide: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, help="The style guide (.docx)."),
    ],
    model: Annotated[str, typer.Option(help="OpenAI model to use.")] = DEFAULT_MODEL,
    reasoning: Annotated[Effort, typer.Option(help="Model reasoning effort.")] = "low",
    batch_size: Annotated[
        int, typer.Option(min=1, max=50, help="Paragraphs per AI request.")
    ] = 5,
    concurrency: Annotated[
        int, typer.Option(min=1, max=64, help="AI requests running at once.")
    ] = 8,
    rules: Annotated[
        bool, typer.Option("--rules/--no-rules", help="Use the rule-based checks.")
    ] = True,
    ai: Annotated[
        bool, typer.Option("--ai/--no-ai", help="Use the AI (needs OPENAI_API_KEY).")
    ] = True,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v", help="Show debug logs.")
    ] = False,
) -> None:
    """Proofread every <p> in an XML file and write INPUT.corrected.xml."""
    started = time.perf_counter()
    logging.basicConfig(
        level=logging.WARNING,  # keep other libraries quiet
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    lang = lang.replace("_", "-")  # accept en_US as en-US
    if not _BCP47.fullmatch(lang):
        raise typer.BadParameter(
            f"{lang!r} is not a BCP-47 tag (try en, en-GB, fr)", param_hint="--lang"
        )

    load_dotenv()  # reads OPENAI_API_KEY from .env
    proofreader: AIProofreader | None = None
    try:
        guide_started = time.perf_counter()
        guide = load_style_guide(style_guide)
        guide_seconds = time.perf_counter() - guide_started
        if ai:
            proofreader = AIProofreader(
                guide.text,
                lang,
                model=model,
                reasoning=reasoning,
                batch_size=batch_size,
                concurrency=concurrency,
            )
            logger.info(
                "AI: %s (reasoning %s), %d paragraphs per request, %d at once",
                model,
                reasoning,
                batch_size,
                concurrency,
            )
        result = asyncio.run(
            proofread_file(input_xml, guide, lang, proofreader, use_rules=rules)
        )
    except (XmlError, StyleGuideError, ProofreadError) as exc:
        logger.error("%s", exc)
        raise typer.Exit(code=1) from exc
    except openai.OpenAIError as exc:  # e.g. no API key
        logger.error("%s (set OPENAI_API_KEY in .env, or use --no-ai)", exc)
        raise typer.Exit(code=1) from exc

    result.seconds = {"style guide": guide_seconds, **result.seconds}
    _log_summary(input_xml, result, proofreader, time.perf_counter() - started)


def _log_summary(
    input_xml: Path, result: Result, ai: AIProofreader | None, total: float
) -> None:
    """The runtime summary: errors found, AI usage, time per file and memory."""
    types = ", ".join(f"{name} {n}" for name, n in result.by_type.most_common())
    logger.info(
        "Found %d errors (rules %d, AI %d)%s",
        result.by_type.total(),
        result.by_source["rules"],
        result.by_source["ai"],
        f": {types}" if types else "",
    )
    if ai is not None:
        usage = ai.usage
        logger.info(
            "AI usage: %d requests, %d input tokens (%d cached), %d output tokens",
            usage["requests"],
            usage["input_tokens"],
            usage["cached_tokens"],
            usage["output_tokens"],
        )
        if usage["failed_batches"]:
            logger.warning(
                "%d AI batches failed; those paragraphs only got rule-based checks",
                usage["failed_batches"],
            )
    stages = ", ".join(f"{stage} {s:.2f} s" for stage, s in result.seconds.items())
    logger.info("Time for %s: %.2f s (%s)", input_xml.name, total, stages)
    logger.info("Peak memory: %.1f MiB", peak_memory_mib())
