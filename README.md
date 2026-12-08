# xml-proofreader

Proofread XML files from the command line.

## Requirements

[uv](https://docs.astral.sh/uv/). It downloads Python 3.13 by itself if you don't have it.

## Setup

```sh
uv sync
```

This creates `.venv/` and installs the project in editable mode, together with the dev tools.
Prefix commands with `uv run` as shown below, or activate the environment first
(`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` elsewhere).

The tool calls Claude through the Anthropic API, so you also need credentials, either:

- a browser sign-in with Anthropic's [`ant` CLI](https://github.com/anthropics/anthropic-cli/releases): `ant auth login`, or
- an API key from <https://platform.claude.com/settings/keys>: copy `.env.example` to `.env` and set
  `ANTHROPIC_API_KEY` there, or export it in your shell.

## Usage

```sh
uv run xml-proofreader --help
uv run xml-proofreader check path/to/file.xml
```

To have `xml-proofreader` available as a command anywhere, outside the project folder:

```sh
uv tool install --editable .
```

## Development

| Task             | Command                  |
| ---------------- | ------------------------ |
| Run the tests    | `uv run pytest`          |
| Lint             | `uv run ruff check .`    |
| Format           | `uv run ruff format .`   |
| Type-check       | `uv run mypy`            |
| Add a dependency | `uv add <package>`       |
| Add a dev tool   | `uv add --dev <package>` |

## Layout

```text
src/xml_proofreader/
    __init__.py    package version
    __main__.py    lets you run `python -m xml_proofreader`
    cli.py         the Typer app: add commands and options here
tests/
    test_cli.py    CLI tests using Typer's CliRunner
samples/           example and sample inputs from the assignment (see samples/README.md)
.env.example       template for local credentials
```
