"""The example questions of the start page."""

import tomllib
from dataclasses import dataclass
from functools import lru_cache

from app.access import Role
from app.documents import DATA

EXAMPLES_FILE = DATA / "examples.toml"
QUESTIONS_FILE = DATA.parent / "eval" / "questions.toml"


@dataclass(frozen=True)
class Example:
    id: str
    role: Role
    shows: str
    question: str
    follow_up: str | None
    expected: str


@lru_cache
def load_examples() -> list[Example]:
    questions = {q["id"]: q for q in tomllib.loads(QUESTIONS_FILE.read_text())["questions"]}
    examples = []
    for entry in tomllib.loads(EXAMPLES_FILE.read_text())["examples"]:
        question = questions[entry["id"]]
        if question["split"] != "development":
            raise ValueError(f"{entry['id']} is a held-out question and must stay unused")
        examples.append(
            Example(
                entry["id"],
                Role(question["role"]),
                entry["shows"],
                question["question"],
                entry.get("follow_up"),
                question["expected"],
            )
        )
    return examples


def examples_for(role: Role) -> list[Example]:
    return [example for example in load_examples() if example.role == role]
