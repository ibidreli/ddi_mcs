# **LE2 PostgreSQL**

Relationale Umsetzung der Lernpfadplanung mit 6 Entitäten.

| Datei | Inhalt |
|---|---|
| `schema.sql` | Tabellen, Constraints, Indizes, Funktionen A-001 bis A-005, Exportansicht |
| `seed.sql` | Beispielbestand `synthetic-v2` |
| `queries.sql` | A-001 bis A-005, CRUD-Demo mit `ROLLBACK`, Ausführungsplan |
| `tests.sql` | 35 Prüfungen, laufen in einer Transaktion ohne bleibende Änderungen |
| `model/` | konzeptionelles Modell (Chen) und relationales Modell als `.dot`, `.png`, `.svg` |

Aufbau und Prüfung über `.\start.ps1` im Projektordner, SQL-Konsole mit `.\start.ps1 -Aktion Shell`.

`src/load.py` prüft vor dem Dateiimport Schlüssel, Werte, Verweise und Zyklen. Schema-Neuaufbau und Laden laufen gemeinsam in einer Transaktion; bei einem Fehler bleibt der vorherige Bestand erhalten. Beim direkten Aufruf von `schema.sql` mit `psql` ist `--single-transaction` zu verwenden.

`src/export.py` prüft den gelesenen Bestand vor dem Schreiben der JSON-Datei. Direkte SQL-Änderungen können mehrstufige Zyklen erzeugen; diese werden von `prerequisite_cycles()` erkannt und von Import und Export abgewiesen.
