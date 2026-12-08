from pathlib import Path

import pytest

from xml_proofreader.injector import paragraph_text
from xml_proofreader.rules import RULES, Rule, active_rules, check
from xml_proofreader.style_guide import load_style_guide
from xml_proofreader.xml_io import find_paragraphs, load_xml

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture(scope="module")
def guide_text(guide_path: Path) -> str:
    return load_style_guide(guide_path).text


@pytest.fixture(scope="module")
def rules(guide_text: str) -> list[Rule]:
    return active_rules(guide_text, "en")


@pytest.mark.parametrize(
    ("text", "wrong", "correction"),
    [
        ("in effect since January, 2020, when", "January, 2020", "January 2020"),
        ("issued on May 12 2021, which", "May 12 2021", "May 12, 2021"),
        ("rose in the 1930's, a trend", "1930's", "1930s"),
        ("update them by 6:00 AM on", "6:00 AM", "6:00 a.m."),
        ("will convene at 3:30PM to", "3:30PM", "3:30 p.m."),
        ("costs exceeded $3,000,000 for", "$3,000,000", "$3 million"),
        ("spent US $4.5 million more", "US $", "US$"),
        (
            "Workers compensation claims",
            "Workers compensation",
            "Workers’ compensation",
        ),
        ("rely on outdated time-frames", "time-frames", "time frames"),
        ("companies operating web sites", "web sites", "websites"),
        ("the U.C.C provisions", "U.C.C", "U.C.C."),
        ("under HIPPA guidelines", "HIPPA", "HIPAA"),
        (
            "The Biden administration issued",
            "Biden administration",
            "Biden Administration",
        ),
        ("ensure that wholly-owned subsidiaries", "wholly-owned", "wholly owned"),
    ],
)
def test_catches_style_errors(
    rules: list[Rule], text: str, wrong: str, correction: str
) -> None:
    found = [(text[i.start : i.end], i.correction) for i in check(text, rules)]
    assert found == [(wrong, correction)]


@pytest.mark.parametrize(
    "text",
    [
        "In January 2022 and on May 12, 2021, at 6:00 a.m.",
        "It cost $50 million, or exactly $2,345,678, in the 1930s.",
        "Executive Order 14028 and Sections 2-302 of the UCC-1 filing.",
        "Workers' compensation, third-party contracts, bylaws and cross-border deals.",
        "Workers’ compensation is the guide's own spelling, with a curly apostrophe.",
        "Nonprofit groups moved toward a post-petition setoff.",
    ],
)
def test_leaves_correct_text_alone(rules: list[Rule], text: str) -> None:
    assert check(text, rules) == []


def test_every_rule_gives_a_reason() -> None:
    assert all(rule.reason for rule in RULES)


def test_finds_the_same_style_errors_as_example_output(rules: list[Rule]) -> None:
    found = []
    for p in find_paragraphs(load_xml(SAMPLES / "example_input.xml")):
        text = paragraph_text(p)
        found += [(text[i.start : i.end], i.correction) for i in check(text, rules)]
    assert sorted(found) == [
        ("$2,000,000", "$2 million"),
        ("January, 2024", "January 2024"),
        ("publicly-owned", "publicly owned"),
    ]


def test_rules_switch_off_for_other_guides_and_languages(guide_text: str) -> None:
    always_on = [rule for rule in RULES if not rule.requires]
    assert active_rules("A completely different style guide.", "en") == always_on
    assert active_rules(guide_text, "fr") == []
    assert active_rules(guide_text, "enm") == []  # Middle English is not English
    assert len(active_rules(guide_text, "en-GB")) > len(always_on)
