"""Ungueltige Exportdaten werden vor Datenbankaenderungen abgewiesen."""
from copy import deepcopy

import pytest

from src import config, dataset
from src.validation import validate


@pytest.fixture
def data():
    return dataset.read_json(config.SEED_JSON)


def test_seed_and_benchmark_data_are_valid(data):
    validate(data)
    validate(dataset.generate(80, 20))
    validate(dataset.generate(10, 400))


@pytest.mark.parametrize("table,column,value", [
    ("courses", "hours", 0),
    ("courses", "hours", True),
    ("courses", "hours", 2**31),
    ("courses", "title", " "),
    ("courses", "course_id", "ungueltig"),
    ("semesters", "semester_id", "SS26"),
    ("semesters", "ends_on", "2025-02-30"),
    ("semesters", "ends_on", "2000-01-01"),
    ("learners", "study_mode", "XX"),
    ("learners", "learner_id", -1),
    ("completions", "completed_on", None),
    ("completions", "run_id", 999),
    ("course_runs", "semester_id", "HS99"),
    ("course_runs", "location_id", 999),
    ("course_runs", "lecturer_id", 999),
    ("prerequisites", "required_course_id", "FEHLT"),
])
def test_invalid_values_and_references(data, table, column, value):
    data[table][0][column] = value
    with pytest.raises(ValueError):
        validate(data)


@pytest.mark.parametrize("table", dataset.TABLES)
def test_duplicate_keys(data, table):
    data[table].append(deepcopy(data[table][0]))
    with pytest.raises(ValueError, match="doppelter Schluessel"):
        validate(data)


@pytest.mark.parametrize("required", ["BASICS", "ML"])
def test_direct_and_transitive_cycles(data, required):
    data["prerequisites"].append({"course_id": "BASICS", "required_course_id": required})
    with pytest.raises(ValueError, match="Zyklus"):
        validate(data)


def test_completion_must_match_run(data):
    data["completions"][0]["run_id"] = 3  # SQL statt BASICS
    with pytest.raises(ValueError, match="Kurs und Durchfuehrung"):
        validate(data)


@pytest.mark.parametrize("table", dataset.TABLES)
def test_missing_table(data, table):
    del data[table]
    with pytest.raises(ValueError, match="Liste fehlt"):
        validate(data)


def test_unique_offer_and_names(data):
    run = deepcopy(data["course_runs"][0])
    run["run_id"] = 999
    data["course_runs"].append(run)
    with pytest.raises(ValueError, match="doppelter Schluessel"):
        validate(data)
    data["course_runs"].pop()
    data["locations"][1]["name"] = data["locations"][0]["name"]
    with pytest.raises(ValueError, match="doppelter Schluessel"):
        validate(data)
