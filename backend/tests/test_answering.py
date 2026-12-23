import json
from datetime import date

import httpx2 as httpx
import pytest

from app.answering import (
    NOT_FOUND,
    Outcome,
    build_messages,
    check_citations,
    generate,
    judge_outcome,
    one_cell_per_line,
)
from app.llm import LanguageModel, ModelError
from app.search import Passage

TODAY = date(2026, 6, 30)


def passage(document_id="HR-003", status="active", effective_to=None):
    return Passage(
        document_id=document_id,
        title="Vacation Policy",
        version="2.0",
        status=status,
        effective_from=date(2026, 1, 1),
        effective_to=effective_to,
        position=2,
        section="2. Entitlement",
        start_page=1,
        end_page=2,
        content="Office: Berlin | Days: 28",
        distance=0.3,
    )


def model_that_writes(*pieces, done_reason="stop", finish=True):
    lines = [{"message": {"content": piece}, "done": False} for piece in pieces]
    if finish:
        end = {"done_reason": done_reason, "prompt_eval_count": 50, "eval_count": 7}
        lines.append({"message": {"content": ""}, "done": True, **end})
    return model_with_lines(lines)


def model_with_lines(lines):
    text = "".join(json.dumps(line) + "\n" for line in lines)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=text))
    return LanguageModel(httpx.Client(transport=transport), "http://ollama.test", "test-model")


@pytest.mark.parametrize(
    ("text", "checked", "cited", "invalid"),
    [
        ("28 days [1].", "28 days [1].", [1], []),
        ("28 days [2, 1].", "28 days [2][1].", [1, 2], []),
        ("28 days [7].", "28 days.", [], [7]),
        ("28 days [1, 7] in Berlin.", "28 days [1] in Berlin.", [1], [7]),
        ("28 days [0].", "28 days.", [], [0]),
        ("A [1][9] and B[2].", "A [1] and B[2].", [1, 2], [9]),
        ("See [the policy] and [x].", "See [the policy] and [x].", [], []),
    ],
)
def test_only_markers_of_existing_passages_remain(text, checked, cited, invalid):
    assert check_citations(text, passage_count=2) == (checked, cited, invalid)


@pytest.mark.parametrize(
    ("text", "cited", "outcome"),
    [
        ("28 days [1].", [1], Outcome.ANSWERED),
        (f"It changes every Monday [1]. {NOT_FOUND}", [1], Outcome.ANSWERED),
        (NOT_FOUND, [], Outcome.NOT_FOUND),
        ("28 days.", [], Outcome.UNVERIFIED),
        ("", [], Outcome.UNVERIFIED),
    ],
)
def test_an_answer_without_a_source_is_unverified(text, cited, outcome):
    assert judge_outcome(text, cited) == outcome


def test_the_model_learns_the_validity_of_every_passage():
    old = passage("HR-002", "superseded", date(2025, 12, 31))
    system, user = build_messages("How many days?", [passage(), old], TODAY)

    assert "Today is 2026-06-30." in system["content"]
    assert (
        '<passage number="1" source="Vacation Policy (HR-003), version 2.0, active, valid from 2026'
        in (user["content"])
    )
    assert (
        "(HR-002), version 2.0, superseded, valid from 2026-01-01 to 2025-12-31, section 2."
        in (user["content"])
    )
    assert user["content"].endswith("Question: How many days?")


def test_table_cells_stand_below_each_other():
    row = "Severity: 2 | Starter: 1 business day | Business: 4 hours"
    assert one_cell_per_line(f"The time starts now.\n{row}") == (
        "The time starts now.\nSeverity: 2\n  - Starter: 1 business day\n  - Business: 4 hours"
    )


def test_the_answer_is_streamed_and_checked_at_the_end():
    model = model_that_writes("28 ", "days [1]", " and more [4].")
    *pieces, answer = generate(model, "How many?", [passage()], TODAY)

    assert pieces == ["28 ", "days [1]", " and more [4]."]
    assert answer.text == "28 days [1] and more."
    assert (answer.outcome, answer.cited, answer.invalid_markers) == (Outcome.ANSWERED, [1], [4])
    assert (answer.usage.prompt_tokens, answer.usage.answer_tokens) == (50, 7)
    assert not answer.usage.cut_off


def test_an_answer_that_reaches_the_limit_is_marked():
    *_, answer = generate(model_that_writes("28", done_reason="length"), "?", [passage()], TODAY)

    assert answer.usage.cut_off


@pytest.mark.parametrize(
    "model",
    [
        model_that_writes("28 days", finish=False),
        model_with_lines([{"error": "out of memory"}]),
    ],
    ids=["stops early", "reports an error"],
)
def test_an_incomplete_answer_is_an_error(model):
    with pytest.raises(ModelError):
        list(generate(model, "How many?", [passage()], TODAY))
