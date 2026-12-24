"""Checks which past time a question names. It decides whether old documents are used."""

from datetime import date

import pytest

from app.periods import named_period

TODAY = date(2026, 6, 30)


@pytest.mark.parametrize(
    "question",
    [
        "How many vacation days do I get?",
        "How many vacation days do I get in 2026?",
        "What will change in 2027?",
        "What changes in January 2027?",
        "What changed after INC-2026-014?",
        "May I book a room?",
        "Is there a marketing budget of 2000 euros?",
        "My taxi receipt is three weeks old. Can I still claim it?",
        "How old must a laptop be before it is replaced?",
        "How long do we keep the data of former employees?",
        "I am used to working at night. Is that allowed?",
    ],
)
def test_a_question_about_today_names_no_period(question):
    period = named_period(question, TODAY)
    # An impossible year like 2000 may give a period, but no document was valid then.
    assert period is None or period[1] < date(2020, 1, 1)


@pytest.mark.parametrize(
    ("question", "start", "end"),
    [
        ("How many days did I have in 2025?", date(2025, 1, 1), date(2025, 12, 31)),
        ("What was the limit in January 2026?", date(2026, 1, 1), date(2026, 1, 31)),
        ("What was the limit on 15 January 2026?", date(2026, 1, 1), date(2026, 1, 31)),
        ("What was the limit on Dec 3rd, 2025?", date(2025, 12, 1), date(2025, 12, 31)),
        ("Compare February 2024 with 2025.", date(2024, 2, 1), date(2025, 12, 31)),
        ("How many days did I have last year?", date(2025, 1, 1), date(2025, 12, 31)),
        ("What did the previous policy say?", date.min, TODAY),
        ("What was the hotel limit under the old travel policy?", date.min, TODAY),
        ("How many vacation days did we used to get?", date.min, TODAY),
    ],
)
def test_a_question_about_the_past_names_its_period(question, start, end):
    assert named_period(question, TODAY) == (start, end)
