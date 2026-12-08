# xml-proofreader

A command-line tool that proofreads every `<p>` element of an XML file with an OpenAI model and
an in-house style guide (.docx). It wraps each error in an `<error>` tag and leaves everything
else exactly as it was: the text of every paragraph keeps the same characters and whitespace.

```xml
<!-- input -->
<p>The healthcare industry have undergone significant transformation since January, 2020, ...</p>

<!-- samples/sample_input.corrected.xml -->
<p>The healthcare industry <error type="grammar" correction="has" reason="Subject and verb do not agree">have</error>
undergone significant transformation since <error type="styleguide" correction="January 2020"
reason="No comma between month and year">January, 2020</error>, ...</p>
```

(Wrapped here for reading. The real output stays on one line, like the input.)

## Setup

You need [uv](https://docs.astral.sh/uv/), which installs Python 3.13 by itself if needed, and an
OpenAI API key.

```sh
git clone https://github.com/u-gayashan/xml-proofreader.git
cd xml-proofreader
uv sync
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
```

Paste your key after `OPENAI_API_KEY=` in `.env` (git ignores that file). A key exported in your
shell as `OPENAI_API_KEY` works too.

The style guide is a third-party document, so it is not in the repository: copy
`Style Guide.docx` from the assignment pack into `samples/`, or pass any path to `--style-guide`.

## Usage

```sh
uv run xml-proofreader samples/sample_input.xml --lang en --style-guide "samples/Style Guide.docx"
```

This writes `samples/sample_input.corrected.xml` next to the input. `python -m xml_proofreader`
works too, and `uv tool install --editable .` puts `xml-proofreader` on your PATH.

| Option | Default | What it does |
| --- | --- | --- |
| `INPUT_XML` | required | The XML file to proofread. |
| `--lang` | required | Language as a BCP-47 tag: `en`, `en-GB`, `fr`, ... (`en_US` is accepted as `en-US`). |
| `--style-guide` | required | The style guide, a .docx file. |
| `--model` | `gpt-6-luna` | The OpenAI model. |
| `--reasoning` | `low` | Reasoning effort: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`. |
| `--batch-size` | `5` | Paragraphs per AI request (1-50). |
| `--concurrency` | `8` | AI requests running at once (1-64). |
| `--rules / --no-rules` | on | The fast rule-based style-guide checks. |
| `--ai / --no-ai` | on | The AI step. `--no-ai` needs no API key. |
| `-v, --verbose` | off | Debug logs, such as the errors that were skipped and why. |

Exit codes: `0` done, `1` the run failed (invalid XML, unreadable style guide, API key or model
rejected), `2` bad arguments (a missing file, a malformed `--lang`). If an AI request still fails
after the SDK's retries, the run goes on: those paragraphs get the rule-based checks only, and a
warning says how many.

## Runtime log

Every run ends with a summary: the errors found, AI usage, the time for the file with a breakdown
by stage, and the peak memory of the process. A run on `sample_input.xml`:

```text
02:23:20 INFO    Loaded style guide Style Guide.docx (1506 words)
02:23:20 INFO    AI: gpt-6-luna (reasoning low), 5 paragraphs per request, 8 at once
02:23:20 INFO    Loaded sample_input.xml
02:23:20 INFO    14 paragraphs, 14 with text to check; 63 style rules apply
02:23:29 INFO    Wrote sample_input.corrected.xml
02:23:29 INFO    Found 46 errors (rules 25, AI 21): styleguide 29, spelling 7, punctuation 6, grammar 3, clarity 1
02:23:29 INFO    AI usage: 3 requests, 10445 input tokens (6414 cached), 2443 output tokens
02:23:29 INFO    Time for sample_input.xml: 9.20 s (style guide 0.03 s, parse 0.00 s, rules 0.01 s, AI 8.87 s, annotate 0.00 s, write 0.00 s)
02:23:29 INFO    Peak memory: 85.9 MiB
```

Peak memory is the whole process (peak resident set), Python and its libraries included.

## How it works

1. **Parse** ([xml_io.py](src/xml_proofreader/xml_io.py)). lxml keeps CDATA, comments,
   namespaces and whitespace, and never loads external entities. Everything before and after the
   root element (XML declaration, DOCTYPE, comments, final newline) is copied byte for byte, and
   Windows line endings are kept.
2. **Extract.** Every `<p>` in any namespace, in document order, nested ones included. A nested
   `<p>` is proofread on its own; its parent's text is the text around it.
3. **Rules** ([rules.py](src/xml_proofreader/rules.py)). About 60 exact checks for the mechanical
   style-guide rules: dates, times, money, preferred words and hyphens. They run in milliseconds,
   cost nothing and never miss. Each style rule names the text of the style guide it comes from,
   and only runs if the style guide you pass contains that text, so another style guide switches
   it off. English only.
4. **AI** ([llm.py](src/xml_proofreader/llm.py)). The paragraphs go to OpenAI in batches of five,
   eight requests at a time, with structured output, so every answer parses. Every request
   carries the same instructions and the whole style guide, so OpenAI caches that prefix after
   the first call. The model quotes each error with a few words of context instead of counting
   character positions, which models get wrong; the code then finds the exact position. Empty
   paragraphs are never sent.
5. **Inject** ([injector.py](src/xml_proofreader/injector.py)). Each `<error>` wraps exactly the
   original characters, and the correction goes in an attribute. Where the rules and the AI flag
   the same text, the rule wins. Errors that overlap, or that cross an inline tag such as `<b>`,
   are skipped. Afterwards the paragraph's text is compared with the original, and the paragraph
   is restored if even one character changed, so the length invariant always holds.
6. **Write** `INPUT.corrected.xml` next to the input.

## How the brief is covered

| The brief asks for | How |
| --- | --- |
| XML path, `--lang` (BCP-47), style guide (.docx) | [cli.py](src/xml_proofreader/cli.py); `--lang` is validated. |
| Keep all elements, attributes, namespaces and CDATA | Steps 1 and 5. `<error>` is created in the paragraph's default namespace, so no `xmlns=""` noise. |
| `<p>` in document order, nested ones included | Step 2. |
| Grammar, spelling, punctuation, capitalization, clarity, style guide | The AI checks all six types; the rules add exact style-guide checks. |
| `<error type correction>` around the original text, `reason` on style-guide errors | Step 5. |
| Length invariant | Step 5, checked after every paragraph. |
| Output `INPUT.corrected.xml` in the input's folder | Step 6. |
| Unchanged when there is nothing to proofread | Empty paragraphs are skipped, error-free ones are untouched, and with `--no-ai --no-rules` the output equals the input byte for byte (tested). |
| Locale-aware proofing | See [Languages](#languages). |
| High performance | Rules first, then batched, parallel AI requests with prompt caching. The AI is about 95% of the time. |
| Runtime log: time per file, memory usage | [Runtime log](#runtime-log), from [metrics.py](src/xml_proofreader/metrics.py). |
| Error handling and logging | One-line error messages, exit codes, retries with backoff, `--verbose`. |
| Extra credit: a reason on every error | Every `<error>` has a `reason`. |
| Extra credit: reliable, efficient use of the style guide | Exact rules for the mechanical parts, switched on by the style guide's own text; the whole guide in a cached prompt for the parts that need judgment. |

## Languages

`--lang` changes what the tool checks against:

- `en` and `en-US`: American English, like the style guide.
- Other English variants such as `en-GB`: that variety's spelling (so `organisations` is
  correct), except where the style guide says otherwise.
- Any other language, such as `fr` or `de`: the AI proofreads by that language's conventions,
  applies only the style-guide rules that make sense in it, and writes its reasons in that
  language. The rule-based checks, which are English-specific, are off.

## Limitations

- An error that crosses an inline tag (`new <b>york</b>`) is skipped: an `<error>` tag cannot wrap
  parts of two elements without changing the document's structure.
- A `<p>` that contains CDATA is left as it is and not sent to the AI, since `<error>` cannot go
  inside CDATA. A warning names the paragraph.
- lxml writes the root element out again, so some equivalent spellings can change in unusual
  files: single-quoted attributes become double-quoted, `<p></p>` becomes `<p/>`, character
  references such as `&#233;` become the character, and DTD entities are expanded. The sample
  files come back identical byte for byte, apart from the `<error>` tags. Files must be UTF-8 or
  another ASCII-compatible encoding.
- Straight quotes and apostrophes are not flagged, as that would mark nearly every paragraph, but
  corrections use the curly ones the style guide asks for.
- The AI's answers vary from run to run. On `sample_input.xml`, the run above found 45 of the 46
  errors in the hand-made answer key in [samples/README.md](samples/README.md); it missed
  `common law` → `common-law`.

## Development

| Task | Command |
| --- | --- |
| Run the tests | `uv run pytest` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Type-check | `uv run mypy` |
| Try the AI step with your key | `uv run python scripts/try_ai.py` |

The tests never call OpenAI: the AI step is faked. Tests that need the real style guide are skipped
until `samples/Style Guide.docx` is in place; the rest use a small generated stand-in.

```text
src/xml_proofreader/
    cli.py          the command line and the runtime summary
    pipeline.py     one file: parse, rules, AI, <error> tags, write
    xml_io.py       read and write XML without changing anything else
    injector.py     wrap errors in <error> tags; guarantees the text is unchanged
    rules.py        exact checks for the mechanical style-guide rules
    llm.py          the OpenAI requests and prompt, and finding each quoted error
    style_guide.py  read the .docx style guide as text
    metrics.py      time per stage and peak memory
    models.py       shared types
tests/              pytest suite
samples/            the assignment's XML files, and an answer key for sample_input.xml
scripts/try_ai.py   quick check that your API key and model work
```
