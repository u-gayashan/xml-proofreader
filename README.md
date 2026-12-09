# xml-proofreader

A command-line tool that proofreads the `<p>` elements of an XML file with an OpenAI model and a
style guide (.docx). Each mistake is wrapped in an `<error>` tag with the correction and a short
reason, for example:

```xml
since <error type="styleguide" correction="January 2020" reason="No comma between month and year">January, 2020</error>,
```

The rest of the file isn't changed.

## Setup

You need [uv](https://docs.astral.sh/uv/) (it installs Python 3.13 if you don't have it) and an
OpenAI API key.

```sh
git clone https://github.com/u-gayashan/xml-proofreader.git
cd xml-proofreader
uv sync
cp .env.example .env    # then add your key: OPENAI_API_KEY=...
```

The style guide isn't in the repo because it's an internal document. Copy `Style Guide.docx` from
the assignment files into `samples/`.

## Usage

```sh
uv run xml-proofreader samples/sample_input.xml --lang en --style-guide "samples/Style Guide.docx"
```

This writes `samples/sample_input.corrected.xml` next to the input.

Other options (`--help` lists them all):

- `--model`: the OpenAI model, `gpt-6-luna` by default
- `--reasoning`: reasoning effort, `low` by default
- `--batch-size` and `--concurrency`: paragraphs per request (5) and requests in parallel (8)
- `--no-ai`: only run the rule checks, no API key needed
- `--no-rules`: only use the AI
- `-v`: debug logs

At the end of each run it logs a summary with the time and memory used. From a run on the sample:

```text
02:23:29 INFO    Found 46 errors (rules 25, AI 21): styleguide 29, spelling 7, punctuation 6, grammar 3, clarity 1
02:23:29 INFO    AI usage: 3 requests, 10445 input tokens (6414 cached), 2443 output tokens
02:23:29 INFO    Time for sample_input.xml: 9.20 s (style guide 0.03 s, parse 0.00 s, rules 0.01 s, AI 8.87 s, annotate 0.00 s, write 0.00 s)
02:23:29 INFO    Peak memory: 85.9 MiB
```

It exits with code 1 if something goes wrong, like invalid XML or a rejected API key. If an AI
request still fails after retries, those paragraphs only get the rule checks and a warning is
logged.

## How it works

- The XML is parsed with lxml, keeping CDATA, comments and namespaces. Anything outside the root
  element (like the XML declaration) is copied over unchanged, and Windows line endings are kept.
- All `<p>` elements are collected in document order, including nested ones.
- Some style guide rules are mechanical (dates, money, a.m./p.m., the preferred word list), so I
  handle them with regexes in `rules.py`. They're instant and free. Each one only runs if its text
  is actually in the style guide you pass in.
- Everything else goes to the model: 5 paragraphs per request, 8 requests at a time, with
  structured output. The instructions and the style guide are the same in every request, so
  OpenAI caches them.
- The model returns the wrong text plus a few words around it instead of character positions
  (models are bad at counting), and the code finds the exact position.
- The `<error>` tags wrap the original text exactly. After a paragraph is annotated, its text is
  compared with the original and the paragraph is restored if anything changed, so the
  length/whitespace requirement always holds.
- `--lang en` uses American English like the style guide. Other English variants (`en-GB`) use
  their own spelling, and for other languages (`fr`, `de`, ...) the model follows that language's
  conventions. The regex rules are English only.

Code is in `src/xml_proofreader/`: `cli.py` (command and summary), `pipeline.py` (the steps for one
file), `xml_io.py`, `rules.py`, `llm.py` (OpenAI), `injector.py` (adds the tags),
`style_guide.py` and `metrics.py`.

## Limitations

- Only `<p>` elements are checked, as the assignment asks, so headings are left alone even when
  they break the style guide.
- An error that spans an inline tag (like `new <b>york</b>`) is skipped.
- Paragraphs with CDATA are skipped, since an `<error>` tag can't go inside CDATA.
- lxml rewrites a few things in unusual files: single-quoted attributes get double quotes,
  `<p></p>` becomes `<p/>`, and character and entity references get expanded. The sample files
  come out identical apart from the error tags.
- Straight quotes aren't flagged (that would flag almost every paragraph), but corrections use the
  curly quotes the style guide asks for.
- Results change a bit between runs. On `sample_input.xml` my runs found 45 of the 46 errors in
  the answer key in `samples/README.md`. The one it keeps missing is `common law` → `common-law`.

## Tests

```sh
uv run pytest
uv run ruff check .
uv run mypy
```

The tests don't call the API. Tests that need `samples/Style Guide.docx` are skipped if it's
missing.
