"""Fast, exact checks for the mechanical rules in the style guide.

These run before the AI. They catch the clear-cut rules (dates, times, money,
preferred spellings) instantly and for free. The AI still reads the whole style
guide and handles everything that needs judgment.

Each rule names the style-guide text it comes from (`requires`). A rule only
runs if the style guide you pass contains that text, so a different style guide
switches it off automatically.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from xml_proofreader.models import ErrorType, Issue

_MONTHS = (
    "January|February|March|April|May|June|July|August|September|October"
    "|November|December"
)
_MONTH_ABBREVIATIONS = r"Jan\.|Feb\.|Mar\.|Apr\.|Aug\.|Sept?\.|Oct\.|Nov\.|Dec\."
_PRESIDENTS = ["Biden", "Trump", "Obama", "Bush", "Clinton", "Reagan", "Carter"]


@dataclass(frozen=True)
class Rule:
    pattern: re.Pattern[str]
    fix: Callable[[re.Match[str]], str | None]  # the correction, or None if it's fine
    type: ErrorType
    reason: str
    requires: str = ""  # style-guide text this rule comes from ("" = always on)


def _money(m: re.Match[str]) -> str | None:
    """$3,000,000 -> $3 million. Exact figures like $2,345,678 are left alone."""
    value = int(m["amount"].replace(",", ""))
    for size, word in ((10**12, "trillion"), (10**9, "billion"), (10**6, "million")):
        if value >= size:
            if value % (size // 100):  # more than 2 decimals: keep the exact figure
                return None
            number = f"{value / size:.2f}".rstrip("0").rstrip(".")
            return f"{m['currency'].replace(' ', '')}{number} {word}"
    return None


def _word(wrong: str, right: str, reason: str, requires: str = "") -> Rule:
    """A preferred-word rule. `wrong` is a regex, and a plural "s" is kept.

    `reason` describes the style-guide rule. The rule is on only if the style
    guide contains `requires`, which defaults to `right`.
    """

    def fix(m: re.Match[str]) -> str:
        fixed = right + m["plural"]
        if right.islower() and m.group()[0].isupper():  # keep sentence-start capitals
            fixed = fixed[0].upper() + fixed[1:]
        return fixed

    return Rule(
        pattern=re.compile(
            rf"(?<![\w-])(?:{wrong})(?P<plural>s?)(?![\w-])", re.IGNORECASE
        ),
        fix=fix,
        type="styleguide",
        reason=reason,
        requires=requires or right,
    )


RULES: list[Rule] = [
    Rule(
        re.compile(
            r"(?P<currency>US ?\$|\$)"
            r"(?P<amount>\d{1,3}(?:,\d{3}){2,}|\d{7,})(?!\d|[.,]\d)"
        ),
        _money,
        "styleguide",
        "Spell out million, billion, etc.",
        "spell out million",
    ),
    Rule(
        re.compile(r"\bUS \$(?=\d)|(?<![\w$])\$ (?=\d)"),
        lambda m: m.group().replace(" ", ""),
        "styleguide",
        "No space between currency symbol and amount",
        "close up space between currency symbol and amount",
    ),
    Rule(
        re.compile(
            rf"\b(?P<month>{_MONTHS}|{_MONTH_ABBREVIATIONS}),\s+(?P<year>\d{{4}})\b"
        ),
        lambda m: f"{m['month']} {m['year']}",
        "styleguide",
        "No comma between month and year",
        "no comma between the month and the year",
    ),
    Rule(
        re.compile(r"\b(?P<decade>\d{3}0)['’]s\b"),
        lambda m: f"{m['decade']}s",
        "styleguide",
        "No apostrophe in plural years",
        "plural forms of years",
    ),
    Rule(
        re.compile(
            r"(?<![\w.:])(?P<time>\d{1,2}(?::\d{2})?)\s*(?P<ap>[ap])\.?\s?m\b\.?",
            re.IGNORECASE,
        ),
        lambda m: f"{m['time']} {m['ap'].lower()}.m.",
        "styleguide",
        "Write a.m. and p.m. in lowercase, after a space",
        '"a.m." and "p.m." (lowercase)',
    ),
    Rule(
        re.compile(rf"\b(?P<date>(?:{_MONTHS}) \d{{1,2}}) (?P<year>\d{{4}})\b"),
        lambda m: f"{m['date']}, {m['year']}",
        "punctuation",
        "Use a comma between the day and the year",
    ),
    _word("acknowledgement", "acknowledgment", "Preferred spelling: acknowledgment"),
    _word("judgement", "judgment", "Preferred spelling: judgment"),
    _word("anti-fraud", "antifraud", "antifraud is one word, no hyphen"),
    _word("attorney client", "attorney-client", "attorney-client is hyphenated"),
    _word("broker dealer", "broker-dealer", "broker-dealer is hyphenated"),
    _word("break-up", "breakup", "The noun breakup is one word, no hyphen"),
    _word("by-law", "bylaw", "bylaws is one word, no hyphen", requires="bylaws"),
    _word("carry-back", "carryback", "The noun carryback is one word, no hyphen"),
    _word("carve-out", "carveout", "The noun carveout is one word, no hyphen"),
    _word("cross ?border", "cross-border", "cross- words take a hyphen"),
    _word("cyber[- ]security", "cybersecurity", "cybersecurity is one word"),
    _word("e-mail", "email", "email is lowercase, no hyphen"),
    _word("look-back", "lookback", "The noun lookback is one word, no hyphen"),
    _word("on-line", "online", "online is one word"),
    _word("non[- ]?profit", "nonprofit", "Most non- words are one word, no hyphen"),
    _word("pre-condition", "precondition", "precondition is one word, no hyphen"),
    _word("pre-existing", "preexisting", "preexisting is one word, no hyphen"),
    _word("pre-filing", "prefiling", "prefiling is one word, no hyphen"),
    _word("pre-trial", "pretrial", "pretrial is one word, no hyphen"),
    _word("pre ?confirmation", "pre-confirmation", "pre-confirmation is hyphenated"),
    _word("pre ?petition", "pre-petition", "pre-petition is hyphenated"),
    _word("post ?filing", "post-filing", "post-filing is hyphenated"),
    _word("post ?petition", "post-petition", "post-petition is hyphenated"),
    _word("record[- ]keeping", "recordkeeping", "recordkeeping is one word"),
    _word("re-determine", "redetermine", "redetermine is one word, no hyphen"),
    _word("roll-over", "rollover", "The noun rollover is one word, no hyphen"),
    _word("roll-up", "rollup", "The noun rollup is one word, no hyphen"),
    _word("set-off", "setoff", "The noun setoff is one word, no hyphen"),
    _word("sub-section", "subsection", "subsection has no hyphen"),
    _word("super[- ]priority", "superpriority", "superpriority is one word"),
    _word("time-?frame", "time frame", "time frame is two words, no hyphen"),
    _word("web[- ]site", "website", "website is one word, lowercase"),
    _word(
        "workers compensation|worker['’]s compensation",
        "workers’ compensation",
        "workers’ compensation is a plural possessive",
    ),
    _word("towards", "toward", "Use the singular toward, not towards"),
    _word("upwards", "upward", "Use the singular upward, not upwards"),
    _word("downwards", "downward", "Use the singular downward, not downwards"),
    _word("backwards", "backward", "Use the singular backward, not backwards"),
    _word("afterwards", "afterward", "Use the singular afterward, not afterwards"),
    _word(r"vs\.?", "versus", "Write versus, never vs."),
    _word("investment advisor", "investment adviser", "Investment adviser ends in -er"),
    _word(
        "financial adviser",
        "financial advisor",
        "Use advisor, except for investment advisers",
    ),
    _word("tax adviser", "tax advisor", "Use advisor, except for investment advisers"),
    _word(
        "legal adviser", "legal advisor", "Use advisor, except for investment advisers"
    ),
    _word("publicly-held", "publicly held", "Do not hyphenate ly adverbs"),
    _word("publicly-owned", "publicly owned", "Do not hyphenate ly adverbs"),
    _word("wholly-owned", "wholly owned", "Do not hyphenate ly adverbs"),
    _word("HIPPA", "HIPAA", "The acronym is HIPAA"),
    _word(r"U\.C\.C(?!\.)|UCC", "U.C.C.", "Write U.C.C. with periods"),
    _word(r"U\.K\.", "UK", "Write UK without periods"),
    _word("covid[- ]?19", "COVID-19", "Write COVID-19 in capitals"),
    *[
        _word(
            f"{name} administration",
            f"{name} Administration",
            "Capitalize Administration for a presidential administration",
            requires="administration",
        )
        for name in _PRESIDENTS
    ],
]


def _normalize(text: str) -> str:
    """Lowercase, straight quotes and single spaces, for comparing with the guide."""
    text = text.translate(str.maketrans("‘’“”", "''\"\""))
    return " ".join(text.lower().split())


def active_rules(style_guide: str, lang: str) -> list[Rule]:
    """The rules to use: English only, and only those the style guide contains."""
    if lang.lower().split("-")[0] != "en":
        return []
    guide = _normalize(style_guide)
    return [rule for rule in RULES if _normalize(rule.requires) in guide]


def check(text: str, rules: list[Rule]) -> list[Issue]:
    """Run the rules over one paragraph's text. Earlier rules take priority."""
    issues = []
    for rule in rules:
        for m in rule.pattern.finditer(text):
            correction = rule.fix(m)
            if correction is not None and correction != m.group():
                issues.append(
                    Issue(m.start(), m.end(), rule.type, correction, rule.reason)
                )
    return issues
