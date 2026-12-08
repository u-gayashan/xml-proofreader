"""Command-line interface for xml-proofreader."""

from pathlib import Path
from typing import Annotated

import typer

from xml_proofreader import __version__

app = typer.Typer(no_args_is_help=True)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"xml-proofreader {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Show the version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Proofread XML files from the command line."""


@app.command()
def check(
    files: Annotated[
        list[Path],
        typer.Argument(
            help="XML files to check.",
            exists=True,
            dir_okay=False,
            readable=True,
        ),
    ],
) -> None:
    """Check XML files for problems."""
    for file in files:
        # Placeholder: the proofreading logic goes here.
        typer.echo(f"{file}: no checks implemented yet")
