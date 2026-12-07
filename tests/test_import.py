"""Dateiimport und Export: gleiche Daten, Validierung und Rollback in beiden Datenbanken."""
import psycopg
import pytest
from neo4j.exceptions import ConstraintError

from src import config, dataset
from src.db import neo4j_driver, pg_connect
from src.export import export_json
from src.load import PG_COLUMNS, load_neo4j, load_postgres


@pytest.fixture(scope="module")
def imported():
    load_postgres(dataset.read_json(config.SEED_JSON), dbname=config.PG_DB_BENCHMARK)
    with pg_connect(config.PG_DB_SEED) as source, pg_connect(config.PG_DB_BENCHMARK) as target:
        yield source, target


@pytest.mark.parametrize("key", dataset.TABLES)
def test_table_identical_after_import(imported, key):
    source, target = imported
    table, columns = PG_COLUMNS[key]
    sql = f"SELECT {', '.join(columns)} FROM lernpfad.{table} ORDER BY {', '.join(columns[:2])}"
    assert source.execute(sql).fetchall() == target.execute(sql).fetchall()


@pytest.fixture
def seed():
    return dataset.read_json(config.SEED_JSON)


@pytest.mark.parametrize("invalid", ["reference", "duplicate", "cycle", "completion"])
def test_invalid_import_preserves_both_databases(seed, invalid):
    load_postgres(seed)
    with neo4j_driver() as driver:
        load_neo4j(seed, driver)
        with pg_connect(config.PG_DB_BENCHMARK) as conn, driver.session() as session:
            before_pg = conn.execute("SELECT payload FROM lernpfad.export_data").fetchone()[0]
            before_neo = graph_snapshot(session)
            if invalid == "reference":
                seed["prerequisites"].append({"course_id": "ML", "required_course_id": "FEHLT"})
            elif invalid == "duplicate":
                seed["courses"].append(seed["courses"][0].copy())
            elif invalid == "cycle":
                seed["prerequisites"].append({"course_id": "BASICS", "required_course_id": "ML"})
            else:
                seed["completions"][0]["run_id"] = 3
            with pytest.raises(ValueError):
                load_postgres(seed)
            with pytest.raises(ValueError):
                load_neo4j(seed, driver)
            assert conn.execute("SELECT payload FROM lernpfad.export_data").fetchone()[0] == before_pg
            assert graph_snapshot(session) == before_neo


def graph_snapshot(session):
    nodes = session.run("MATCH (n) RETURN labels(n) AS labels, properties(n) AS properties "
                        "ORDER BY labels(n)[0], toString(n.id)").values()
    edges = session.run("MATCH (a)-[r]->(b) RETURN labels(a), a.id, type(r), properties(r), labels(b), b.id "
                        "ORDER BY labels(a)[0], toString(a.id), type(r), labels(b)[0], toString(b.id)").values()
    return nodes, edges


def test_postgres_rolls_back_schema_and_data_on_database_error(seed, tmp_path, monkeypatch):
    load_postgres(seed)
    schema = tmp_path / "schema.sql"
    schema.write_text(config.SCHEMA_SQL.read_text(encoding="utf-8") +
                      "\nALTER TABLE lernpfad.course ADD CHECK (hours < 2);\n", encoding="utf-8")
    monkeypatch.setattr(config, "SCHEMA_SQL", schema)
    with pytest.raises(psycopg.errors.CheckViolation):
        load_postgres(seed)
    with pg_connect(config.PG_DB_BENCHMARK) as conn:
        assert conn.execute("SELECT payload FROM lernpfad.export_data").fetchone()[0] == seed
        assert conn.execute("SELECT count(*) FROM lernpfad.all_prerequisites('ML')").fetchone()[0] == 6


def test_neo4j_rolls_back_all_batches_on_database_error(seed, monkeypatch):
    with neo4j_driver() as driver, driver.session() as session:
        load_neo4j(seed, driver)
        session.run("CREATE CONSTRAINT import_test_title FOR (c:Course) REQUIRE c.title IS UNIQUE").consume()
        try:
            before = graph_snapshot(session)
            # Diese zusaetzliche DB-Regel ist nicht Teil der Dateivalidierung.
            seed["courses"][1]["title"] = seed["courses"][0]["title"]
            monkeypatch.setattr(config, "IMPORT_BATCH", 1)
            with pytest.raises(ConstraintError):
                load_neo4j(seed, driver)
            assert graph_snapshot(session) == before
        finally:
            session.run("DROP CONSTRAINT import_test_title IF EXISTS").consume()


def test_cyclic_export_preserves_existing_file(seed, tmp_path):
    load_postgres(seed)
    path = tmp_path / "export.json"
    path.write_text("vorheriger Export\n", encoding="utf-8")
    with pg_connect(config.PG_DB_BENCHMARK) as conn:
        conn.execute("INSERT INTO lernpfad.prerequisite VALUES ('BASICS', 'ML')")
        try:
            with pytest.raises(ValueError, match="Zyklus"):
                export_json(path, dbname=config.PG_DB_BENCHMARK)
            assert path.read_text(encoding="utf-8") == "vorheriger Export\n"
        finally:
            conn.execute("DELETE FROM lernpfad.prerequisite WHERE course_id = 'BASICS'")


def test_valid_export_matches_seed(seed, tmp_path):
    load_postgres(seed)
    path = tmp_path / "export.json"
    assert export_json(path, dbname=config.PG_DB_BENCHMARK) == seed
    assert dataset.read_json(path) == seed


def test_import_rejects_invalid_data():
    data = dataset.read_json(config.SEED_JSON)
    data["prerequisites"].append({"course_id": "ML", "required_course_id": "FEHLT"})
    with pytest.raises(ValueError, match="unbekannter Verweis"):
        load_postgres(data, dbname=config.PG_DB_BENCHMARK)
