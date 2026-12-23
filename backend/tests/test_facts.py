"""Checks that the list of facts behind the PDFs is complete and does not contradict itself."""

import re
import tomllib
from datetime import date, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def facts():
    return tomllib.loads((ROOT / "data" / "facts.toml").read_text(encoding="utf-8"))


def euros(text):
    return float(text.removeprefix("€").replace(",", ""))


def minutes_between(start, end):
    delta = datetime.strptime(end, "%H:%M") - datetime.strptime(start, "%H:%M")
    return delta.total_seconds() / 60


def test_every_planned_document_has_facts(facts):
    design = (ROOT / "docs" / "DATASET.md").read_text(encoding="utf-8")
    planned = set(re.findall(r"^\| ((?:HR|FIN|IT|SEC|SUP|ENG)-\d{3}) \|", design, re.MULTILINE))
    used = {document for section in facts.values() for document in section["documents"]}

    assert len(planned) == 28
    assert used == planned


def test_hiring_plan_adds_up(facts):
    plan = facts["hiring_plan"]
    hires = sum(role["count"] for role in plan["roles"])
    second_quarter = sum(role["count"] for role in plan["roles"] if role["quarter"] == "Q2")
    budget = dict(plan["budget"])

    assert hires == plan["new_roles"]
    assert plan["headcount_start"] + second_quarter == plan["headcount_mid_year"]
    assert plan["headcount_start"] + hires == plan["headcount_end"]
    assert plan["headcount_mid_year"] == facts["handbook"]["employees"]
    assert budget.pop("Total") == sum(budget.values())
    assert budget["Referral bonuses"] % euros(facts["referral"]["bonus"]) == 0


def test_hiring_plan_uses_known_levels(facts):
    levels = {level.split()[0] for level in facts["salary_bands"]["levels"]}

    assert {role["level"] for role in facts["hiring_plan"]["roles"]} <= levels


@pytest.mark.parametrize("office", ["berlin", "lisbon"])
def test_salary_bands_rise_without_overlap(facts, office):
    for family, bands in facts["salary_bands"][office].items():
        amounts = [amount for band in bands for amount in band]

        assert len(bands) == len(facts["salary_bands"]["levels"]), family
        assert amounts == sorted(set(amounts)), family


def test_each_rating_has_a_recommended_increase(facts):
    increases = facts["compensation_review"]["recommended_increase"]

    assert len(increases) == len(facts["rating_scale"]["names"])


def test_incident_timeline_matches_the_reported_durations(facts):
    report = facts["incident_report"]
    timeline = report["timeline"]
    times = list(timeline.values())

    assert times == sorted(times)
    for start, end, expected in [
        ("deployed", "service_restored", report["longest_delay"]),
        ("acknowledged", "cause_found", report["minutes_to_cause"]),
        ("cause_found", "service_restored", report["minutes_to_rollback"]),
    ]:
        assert f"{minutes_between(timeline[start], timeline[end]):.0f} minutes" == expected


def test_incident_response_met_the_procedure(facts):
    timeline = facts["incident_report"]["timeline"]
    procedure = facts["on_call"]
    acknowledged = minutes_between(timeline["page_sent"], timeline["acknowledged"])
    informed = minutes_between(timeline["acknowledged"], timeline["status_message"])

    assert acknowledged <= int(procedure["acknowledge_within"].split()[0])
    assert informed <= int(procedure["first_status_message_within"].split()[0])


def test_incident_report_was_written_in_time(facts):
    report = facts["incident_report"]
    start, end = date.fromisoformat(report["date"]), date.fromisoformat(report["report_date"])
    days = range(start.toordinal() + 1, end.toordinal() + 1)
    working_days = sum(date.fromordinal(day).weekday() < 5 for day in days)

    assert working_days <= int(facts["on_call"]["incident_report_within"].split()[0])


def test_old_and_new_travel_limits_differ_for_every_city(facts):
    old, new = facts["travel_2024"]["limits"], facts["travel_2026"]["limits"]

    assert old.keys() == new.keys()
    for city in old:
        assert all(euros(a) < euros(b) for a, b in zip(old[city], new[city], strict=True)), city


def test_deliberate_conflicts_are_still_there(facts):
    new_vacation = facts["vacation_2026"]
    old_days = facts["vacation_2024"]["days"]
    remote, onboarding = facts["remote_work"], facts["onboarding"]

    assert len({old_days, new_vacation["days_berlin"], new_vacation["days_lisbon"]}) == 3
    assert remote["home_office_budget"] != onboarding["home_office_budget"]


def test_support_tables_have_one_value_for_each_plan(facts):
    support = facts["support"]
    rows = [support["availability"], support["service_credit"]]
    rows += [*support["first_response"].values(), *support["update_interval"].values()]

    assert all(len(row) == len(support["plans"]) for row in rows)
