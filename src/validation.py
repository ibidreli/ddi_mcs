"""Prueft das gemeinsame Datenformat vor Import und Export."""
from collections import deque
from datetime import date
import re


COLUMNS = {
    "semesters": ("semester_id", "name", "starts_on", "ends_on"),
    "locations": ("location_id", "name"),
    "lecturers": ("lecturer_id", "display_name"),
    "courses": ("course_id", "title", "hours"),
    "learners": ("learner_id", "display_name", "study_mode"),
    "prerequisites": ("course_id", "required_course_id"),
    "course_runs": ("run_id", "course_id", "semester_id", "location_id", "lecturer_id", "study_mode"),
    "completions": ("learner_id", "course_id", "run_id", "completed_on"),
}
KEYS = {
    "semesters": ("semester_id",), "locations": ("location_id",),
    "lecturers": ("lecturer_id",), "courses": ("course_id",),
    "learners": ("learner_id",), "course_runs": ("run_id",),
    "prerequisites": ("course_id", "required_course_id"),
    "completions": ("learner_id", "course_id"),
}
REFERENCES = (
    ("prerequisites", "course_id", "courses"),
    ("prerequisites", "required_course_id", "courses"),
    ("course_runs", "course_id", "courses"),
    ("course_runs", "semester_id", "semesters"),
    ("course_runs", "location_id", "locations"),
    ("course_runs", "lecturer_id", "lecturers"),
    ("completions", "learner_id", "learners"),
    ("completions", "course_id", "courses"),
    ("completions", "run_id", "course_runs"),
)


def unique(rows: list[dict], columns: tuple[str, ...], table: str) -> None:
    seen = set()
    for row in rows:
        key = tuple(row[c] for c in columns)
        if key in seen:
            raise ValueError(f"{table}: doppelter Schluessel {columns}: {key}")
        seen.add(key)


def validate(data: dict) -> None:
    """Schluessel, Wertebereiche, Verweise und azyklische Voraussetzungen pruefen."""
    if not isinstance(data, dict):
        raise ValueError("Der Datenbestand muss ein JSON-Objekt sein")
    for table, columns in COLUMNS.items():
        if not isinstance(data.get(table), list):
            raise ValueError(f"{table}: Liste fehlt")
        for row in data[table]:
            if not isinstance(row, dict) or any(row.get(c) is None for c in columns):
                raise ValueError(f"{table}: Pflichtfeld fehlt oder ist null")
            for column in columns:
                value = row[column]
                if column in ("learner_id", "run_id", "location_id", "lecturer_id", "hours"):
                    if type(value) is not int or not 0 < value <= 2_147_483_647:
                        raise ValueError(f"{table}.{column}: positive 32-Bit-Ganzzahl erwartet")
                elif not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{table}.{column}: nichtleerer Text erwartet")
                elif column.endswith("_on"):
                    try:
                        date.fromisoformat(value)
                    except ValueError as error:
                        raise ValueError(f"{table}.{column}: ungueltiges Datum {value!r}") from error
                elif column == "study_mode" and value not in ("VZ", "TZ"):
                    raise ValueError(f"{table}.study_mode: VZ oder TZ erwartet")
        unique(data[table], KEYS[table], table)

    for row in data["courses"]:
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,15}", row["course_id"]):
            raise ValueError(f"Ungueltiger Kurscode: {row['course_id']!r}")
    for row in data["semesters"]:
        if not re.fullmatch(r"(HS|FS)[0-9]{2}", row["semester_id"]):
            raise ValueError(f"Ungueltige Semester-ID: {row['semester_id']!r}")
        if date.fromisoformat(row["ends_on"]) <= date.fromisoformat(row["starts_on"]):
            raise ValueError("Semesterende muss nach dem Beginn liegen")
    for table in ("semesters", "locations"):
        unique(data[table], ("name",), table)
    unique(data["course_runs"], ("course_id", "semester_id", "location_id", "study_mode"), "course_runs")

    ids = {table: {r[KEYS[table][0]] for r in data[table]}
           for table in KEYS if len(KEYS[table]) == 1}
    for table, column, target in REFERENCES:
        for row in data[table]:
            if row[column] not in ids[target]:
                raise ValueError(f"{table}.{column}: unbekannter Verweis {row[column]!r}")
    run_courses = {r["run_id"]: r["course_id"] for r in data["course_runs"]}
    for row in data["completions"]:
        if run_courses[row["run_id"]] != row["course_id"]:
            raise ValueError("completions: Kurs und Durchfuehrung passen nicht zusammen")

    # Topologische Sortierung erkennt auch lange Zyklen ohne Python-Rekursion.
    graph = {cid: [] for cid in ids["courses"]}
    incoming = dict.fromkeys(graph, 0)
    for row in data["prerequisites"]:
        graph[row["course_id"]].append(row["required_course_id"])
        incoming[row["required_course_id"]] += 1
    ready = deque(cid for cid, degree in incoming.items() if degree == 0)
    visited = 0
    while ready:
        visited += 1
        for required in graph[ready.popleft()]:
            incoming[required] -= 1
            if incoming[required] == 0:
                ready.append(required)
    if visited != len(graph):
        raise ValueError("Voraussetzungen enthalten einen Zyklus")
