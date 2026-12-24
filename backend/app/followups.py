"""Completes a question that only makes sense together with the conversation before it.

"And in Lisbon?" finds nothing in a search, because the topic is missing. The local model turns it
into a full question first. Search and answer then work as for any other question, and the page
shows the completed question, so that a misunderstanding is visible.
"""

import re
import time
from dataclasses import dataclass

from app.llm import LanguageModel, Usage

TURNS = 2  # how many earlier questions the model sees
ANSWER_LENGTH = 500  # characters of an earlier answer; enough to know what "it" refers to
MAX_TOKENS = 100

INSTRUCTION = """\
You prepare questions for a search in company documents. You receive a conversation and the next \
question. Write the next question so that somebody who has not seen the conversation understands it.

- Replace words like "it", "there" and "that" and short questions like "And in Berlin?" with \
what they refer to. Keep the topic, place, year, person and product from the conversation if \
they still apply.
- If the next question is already complete or starts a new topic, repeat it word for word.
- Do not answer the question and do not add anything that nobody said.
- Write one question and nothing else."""

MARKERS = re.compile(r"\s*\[\d+\]")


@dataclass(frozen=True)
class Turn:
    question: str
    answer: str


@dataclass(frozen=True)
class Understood:
    question: str  # what is searched for and answered
    seconds: float


def build_messages(turns: list[Turn], question: str) -> list[dict]:
    conversation = "\n\n".join(
        f"Question: {turn.question}\nAnswer: {MARKERS.sub('', turn.answer)[:ANSWER_LENGTH]}"
        for turn in turns[-TURNS:]
    )
    content = (
        f"<conversation>\n{conversation}\n</conversation>\n\n"
        f"Next question: {question}\n\nThe next question in complete form:"
    )
    return [{"role": "system", "content": INSTRUCTION}, {"role": "user", "content": content}]


def understand(model: LanguageModel, turns: list[Turn], question: str) -> Understood:
    """The first question of a conversation stays as it is and costs no time."""
    if not turns:
        return Understood(question, 0)
    start = time.perf_counter()
    pieces = []
    for item in model.write(build_messages(turns, question), MAX_TOKENS):
        if not isinstance(item, Usage):
            pieces.append(item)
        elif item.cut_off:  # not a question, so the original is the better choice
            pieces.clear()
    lines = "".join(pieces).strip().splitlines()
    complete = lines[0].strip().strip('"') if lines else question
    return Understood(complete or question, time.perf_counter() - start)
