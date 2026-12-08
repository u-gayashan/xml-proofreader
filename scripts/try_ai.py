"""Quick manual check that the AI step works with your OpenAI key.

Usage:  uv run python scripts/try_ai.py [model]
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

from xml_proofreader.llm import DEFAULT_MODEL, AIProofreader
from xml_proofreader.style_guide import load_style_guide

load_dotenv()  # reads OPENAI_API_KEY from .env
guide = load_style_guide(next(Path("samples").glob("*.docx")))
model = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL
ai = AIProofreader(guide.text, "en", model=model)
text = "The committe has decided to postpone the meeting untill next wednesday."

issues = asyncio.run(ai.proofread([text]))[0]
for issue in issues:
    wrong = text[issue.start : issue.end]
    print(f"{wrong!r:13} -> {issue.correction!r:13} {issue.type}: {issue.reason}")
print(dict(ai.usage))
