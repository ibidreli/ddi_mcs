# **Vergleich**

Messung von A-001 und A-003 in PostgreSQL und Neo4j mit erzeugten Datensätzen (K1 bis K3).

- **Reihen:** `depth` (Tiefe 5 bis 80 mit Zusatzkanten), `width` (Tiefe 10, 20 bis 400 Kurse pro Stufe) und `chain` (Tiefe 5 bis 80 ohne Zusatzkanten, Tiefe gleich Rekursionsschritte)
- **Zeiten:** `ms` misst die gesamte Clientabfrage inklusive Übertragung. `A-001-count` zählt dieselben erreichbaren Kurse und gibt eine Zeile zurück. Die Abfrage unterscheidet sich auch bei Sortierung, Eigenschaften und Aggregation von A-001. Ihre Zeit ist deshalb keine reine Traversierungszeit; die Differenz zu A-001 ist keine isolierte Übertragungszeit und kann durch Messstreuung negativ sein
- **`recursion_depth`:** tatsächliche Anzahl Rekursionsschritte von A-001 im Szenario

| Datei | Inhalt |
|---|---|
| `benchmark.pct.py` | Notebook zur Auswertung, erzeugt Tabelle und Diagramme |
| `results/benchmark.csv` | Einzelmessungen, je 20 Läufe pro Szenario, Abfrage und Datenbank |
| `results/environment.json` | Versionen und Messparameter |
| `results/benchmark-summary.md` | Medianwerte pro Szenario |
| `results/*.png` | Diagramme K3 und Faktor |
| `results/explain-chain-80.txt` | Ausführungsplan von `A-001-count` in PostgreSQL, Kette Tiefe 80, mit Standardeinstellungen und mit erzwungenem Indexzugriff |
| `results/profile-completed.md` | db hits und Zeit von A-002 und A-003 mit und ohne Kante `COMPLETED` (`python -m src.profile_completed`) |

Messung mit `.\start.ps1 -Aktion Messen`, K4 mit `.venv\Scripts\python -m src.k4`.
