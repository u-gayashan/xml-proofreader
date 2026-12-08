"""End-to-end tests of the command. They use --no-ai, so no API key is needed."""

import logging
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from xml_proofreader.cli import app

SAMPLES = Path(__file__).parent.parent / "samples"
runner = CliRunner()


def test_writes_corrected_file_next_to_the_input(
    tmp_path: Path, tiny_guide: Path
) -> None:
    src = tmp_path / "example_input.xml"
    shutil.copy(SAMPLES / "example_input.xml", src)

    args = [str(src), "--lang", "en", "--style-guide", str(tiny_guide), "--no-ai"]
    result = runner.invoke(app, args)

    assert result.exit_code == 0, result.output
    out = (tmp_path / "example_input.corrected.xml").read_text(encoding="utf-8")
    assert '<error type="styleguide" correction="$2 million"' in out
    assert '<error type="styleguide" correction="January 2024"' in out


def test_logs_errors_time_and_memory(
    tmp_path: Path, tiny_guide: Path, caplog: pytest.LogCaptureFixture
) -> None:
    src = tmp_path / "in.xml"
    shutil.copy(SAMPLES / "example_input.xml", src)

    args = [str(src), "--lang", "en", "--style-guide", str(tiny_guide), "--no-ai"]
    with caplog.at_level(logging.INFO, logger="xml_proofreader"):
        result = runner.invoke(app, args)

    assert result.exit_code == 0, result.output
    assert "Found 3 errors (rules 3, AI 0): styleguide 3" in caplog.text
    assert "Time for in.xml: " in caplog.text
    assert "Peak memory: " in caplog.text


def test_without_rules_or_ai_the_output_equals_the_input(
    tmp_path: Path, tiny_guide: Path
) -> None:
    src = tmp_path / "in.xml"
    shutil.copy(SAMPLES / "sample_input.xml", src)

    args = [str(src), "--lang", "en", "--style-guide", str(tiny_guide)]
    result = runner.invoke(app, [*args, "--no-ai", "--no-rules"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "in.corrected.xml").read_bytes() == src.read_bytes()


def test_rejects_a_bad_language_tag(tiny_guide: Path) -> None:
    src = str(SAMPLES / "example_input.xml")
    args = [src, "--lang", "english!", "--style-guide", str(tiny_guide), "--no-ai"]
    assert runner.invoke(app, args).exit_code == 2


def test_reports_invalid_xml_and_missing_files(
    tmp_path: Path, tiny_guide: Path
) -> None:
    guide = str(tiny_guide)
    bad = tmp_path / "bad.xml"
    bad.write_text("<doc><p>not closed</doc>")
    args = [str(bad), "--lang", "en", "--style-guide", guide, "--no-ai"]
    assert runner.invoke(app, args).exit_code == 1

    missing = [str(tmp_path / "nope.xml"), "--lang", "en", "--style-guide", guide]
    assert runner.invoke(app, missing).exit_code == 2
