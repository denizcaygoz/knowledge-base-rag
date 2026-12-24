"""Finds out whether a question is about the past, so that old documents can be used for it."""

import re
from datetime import date, timedelta

Period = tuple[date, date]

MONTHS = [
    *("january", "february", "march", "april", "may", "june"),
    *("july", "august", "september", "october", "november", "december"),
]
MONTH = "|".join(f"{name[:3]}(?:{name[3:]})?" for name in MONTHS)
YEAR = re.compile(r"\b(20\d\d)\b")
# "January 2026", "15 January 2026", "Jan 15, 2026"
MONTH_AND_YEAR = re.compile(
    rf"\b({MONTH})\.?\s+(?:\d{{1,2}}(?:st|nd|rd|th)?,?\s+)?(20\d\d)\b", re.I
)
LAST_YEAR = re.compile(r"\blast year\b", re.I)
# "old" alone is not enough: "a three weeks old receipt" and "former employees" are about today.
RULE = r"(?:polic(?:y|ies)|guides?|rules?|versions?|documents?|process|procedure|limits?|budgets?)"
OLD_VERSION = re.compile(
    rf"\b(?:previous|former|old|older|superseded)\s+(?:[\w&-]+\s+){{0,3}}{RULE}\b"
    r"|(?<!\bam )(?<!\bare )(?<!\bis )(?<!\bget )(?<!\bgot )(?<!\bbe )\bused to\b",
    re.I,
)


def end_of_month(year: int, month: int) -> date:
    return date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)


def named_period(question: str, today: date) -> Period | None:
    """The past time that a question names, or None if it is about the rules of today.

    The current year alone means today. The rules only know the wordings above, so a question like
    "What was the limit in January?" counts as one about today.
    """
    periods: list[Period] = []
    for name, year in MONTH_AND_YEAR.findall(question):
        month = [m[:3] for m in MONTHS].index(name[:3].lower()) + 1
        periods.append((date(int(year), month, 1), end_of_month(int(year), month)))
    for year in map(int, YEAR.findall(MONTH_AND_YEAR.sub("", question))):
        if year < today.year:
            periods.append((date(year, 1, 1), date(year, 12, 31)))
    if LAST_YEAR.search(question):
        periods.append((date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)))
    if OLD_VERSION.search(question):
        periods.append((date.min, today))
    past = [(start, end) for start, end in periods if start <= today]
    if not past:
        return None
    return min(start for start, _ in past), max(end for _, end in past)
