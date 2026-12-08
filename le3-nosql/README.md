# **LE3 Neo4j**

Graphumsetzung derselben Problemstellung mit denselben Daten wie PostgreSQL.

| Datei | Inhalt |
|---|---|
| `schema.cypher` | eindeutige `id` für alle 6 Knotentypen |
| `import.cypher` | Import aus `data/seed.json`. Die Blöcke erwarten den Parameter `$rows` und werden deshalb über `src/load.py` ausgeführt, nicht direkt in `cypher-shell` |
| `queries.cypher` | A-001 bis A-005 mit denselben Parametern wie die SQL-Funktionen |
| `model/` | Property-Graph-Modell als `.dot`, `.png`, `.svg` |

Gleiche Ergebnisse wie PostgreSQL prüft `tests/test_equivalence.py` (K1). Neo4j Browser unter <http://localhost:7474>, Cypher-Konsole mit `.\start.ps1 -Aktion Cypher`.

`src/load.py` validiert Schlüssel, Werte, Verweise, passende Durchführungen und azyklische Voraussetzungen vor dem Import. So werden unbekannte Verweise abgewiesen, statt durch `MATCH` stillschweigend zu entfallen. Leeren und sämtliche Importblöcke laufen in einer Datentransaktion. Bei einem Fehler wird der vorherige Datenbestand wiederhergestellt. Die Eindeutigkeitsregeln werden davor separat angelegt und bleiben bestehen.
