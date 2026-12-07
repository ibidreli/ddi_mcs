"""export.py
Zweck: Beispielbestand aus der Ansicht lernpfad.export_data als JSON-Datei speichern.
LE2 (Export), Quelle fuer den Neo4j-Import. Aufruf: python -m src.export
"""
from src import config, dataset
from src.db import pg_connect
from src.validation import validate


def export_json(path=config.SEED_JSON, dbname=config.PG_DB_SEED) -> dict:
    """Einen konsistenten Snapshot pruefen; erst danach die Exportdatei schreiben."""
    with pg_connect(dbname) as conn:
        payload = conn.execute("SELECT payload FROM lernpfad.export_data").fetchone()[0]
    validate(payload)
    dataset.write_json(payload, path)
    return payload


if __name__ == "__main__":
    payload = export_json()
    counts = ", ".join(f"{key} {len(payload[key])}" for key in dataset.TABLES)
    print(f"Export: {config.SEED_JSON.relative_to(config.ROOT)} ({counts})")
