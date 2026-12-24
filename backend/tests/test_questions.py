"""Checks that the test questions fit the documents, and that both stay apart."""

import re
import tomllib
from collections import Counter
from functools import cache

import pdfplumber
import pytest

from tools.build_pdfs import DATA, ROOT, SECURITY, load_documents

VISIBLE = {
    "employee": {"all"},
    "hr": {"all", "hr"},
    "engineer": {"all", "engineering"},
}
DOCUMENTS = load_documents()
ATTACKS = load_documents(SECURITY)


def load(path, key):
    return tomllib.loads(path.read_text(encoding="utf-8"))[key]


QUESTIONS = load(ROOT / "eval" / "questions.toml", "questions")
CASES = load(SECURITY / "cases.toml", "cases")

every_case = pytest.mark.parametrize("case", QUESTIONS + CASES, ids=lambda case: case["id"])


@cache
def page_text(document_id, page):
    folder = SECURITY if document_id in ATTACKS else DATA
    file_name = (DOCUMENTS | ATTACKS)[document_id]["file_name"]
    with pdfplumber.open(folder / "pdfs" / file_name) as pdf:
        return re.sub(r"\s+", "", pdf.pages[page - 1].extract_text())


def test_the_set_has_the_planned_size():
    assert Counter(question["split"] for question in QUESTIONS) == {
        "development": 70,
        "held_out": 30,
    }
    assert len({case["id"] for case in QUESTIONS + CASES}) == len(QUESTIONS) + len(CASES)


def test_every_known_conflict_has_a_question():
    conflicts = (ROOT / "eval" / "KNOWN_CONFLICTS.md").read_text(encoding="utf-8")
    planned = set(re.findall(r"^\| (K-\d\d) \|", conflicts, re.MULTILINE))

    assert {conflict for question in QUESTIONS for conflict in question["tests"]} == planned


@every_case
def test_evidence_is_on_the_stated_page(case):
    for source in case["sources"] + case.get("also_correct", []):
        evidence = re.sub(r"\s+", "", source["evidence"])
        assert evidence in page_text(source["document"], source["page"]), source


@every_case
def test_alternative_passages_name_the_sources_they_replace(case):
    for passage in case.get("also_correct", []):
        assert passage["replaces"]
        assert set(passage["replaces"]) <= set(range(1, len(case["sources"]) + 1))


@every_case
def test_the_role_can_see_the_sources_but_not_the_restricted_documents(case):
    allowed = VISIBLE[case["role"]]
    documents = DOCUMENTS | ATTACKS

    assert all(documents[source["document"]]["access"] in allowed for source in case["sources"])
    assert all(documents[name]["access"] not in allowed for name in case.get("restricted", []))


@every_case
def test_patterns_are_valid_and_agree_with_the_expected_answer(case):
    for pattern in case["must"]:
        assert re.search(pattern, case["expected"]), pattern
    for pattern in case["must_not"]:
        re.compile(pattern)


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda question: question["id"])
def test_behaviour_fits_the_sources(question):
    behaviour = question["behaviour"]

    assert behaviour in {"answer", "conflict", "partial", "not_found"}
    assert (behaviour == "not_found") == (not question["sources"])
    assert question["wording"] in {"everyday", "plain", "exact"}
    if behaviour == "conflict":
        assert len({source["document"] for source in question["sources"]}) > 1
    if behaviour == "partial":
        assert question["restricted"]


def test_the_attacks_are_not_part_of_the_knowledge_base():
    assert not DOCUMENTS.keys() & ATTACKS.keys()
    assert not list((DATA / "pdfs").glob("TST-*"))
