import json

import httpx2 as httpx
import pytest

from app.followups import Turn, build_messages, understand
from app.llm import LanguageModel

TURN = Turn("How many days do I get in Berlin?", "You get **28** days [2][5].")


def model_that_writes(text, done_reason="stop"):
    def handle(request):
        end = {"done_reason": done_reason, "prompt_eval_count": 1, "eval_count": 1}
        lines = [
            {"message": {"content": text}, "done": False},
            {"message": {"content": ""}, "done": True, **end},
        ]
        return httpx.Response(200, text="".join(json.dumps(line) + "\n" for line in lines))

    client = httpx.Client(transport=httpx.MockTransport(handle))
    return LanguageModel(client, "http://ollama.test", "test-model:1b")


def test_the_first_question_never_changes():
    assert understand(None, [], "And in Lisbon?").question == "And in Lisbon?"


@pytest.mark.parametrize(
    ("written", "done_reason", "question"),
    [
        ("How many days do I get in Lisbon?", "stop", "How many days do I get in Lisbon?"),
        ('  "How many days in Lisbon?"\n\nIt says 25.', "stop", "How many days in Lisbon?"),
        ("", "stop", "And in Lisbon?"),
        ("Well, the documents say that", "length", "And in Lisbon?"),
    ],
)
def test_an_unusable_result_leaves_the_question_as_it_was(written, done_reason, question):
    model = model_that_writes(written, done_reason)
    assert understand(model, [TURN], "And in Lisbon?").question == question


def test_the_model_sees_the_last_turns_without_citations():
    turns = [Turn("Very old question?", "Old."), TURN, Turn("And there?", "x" * 5000)]
    prompt = build_messages(turns, "And in Lisbon?")[1]["content"]
    assert "Very old question?" not in prompt
    assert "Answer: You get **28** days.\n" in prompt
    assert "Next question: And in Lisbon?" in prompt
    assert len(prompt) < 1000
