"""Tests for the command-line interface."""

from pathlib import Path

from typer.testing import CliRunner

from xml_proofreader import __version__
from xml_proofreader.cli import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert __version__ in result.output


def test_check_accepts_an_existing_file(tmp_path: Path) -> None:
    xml_file = tmp_path / "sample.xml"
    xml_file.write_text("<root/>", encoding="utf-8")

    result = runner.invoke(app, ["check", str(xml_file)])

    assert result.exit_code == 0
    assert "sample.xml" in result.output


def test_check_rejects_a_missing_file(tmp_path: Path) -> None:
    result = runner.invoke(app, ["check", str(tmp_path / "missing.xml")])

    assert result.exit_code == 2
