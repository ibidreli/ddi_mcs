# ---
# jupyter:
#   jupytext:
#     formats: ipynb,.pct.py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.6
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # **Auswertung der Messung**
#
# Wertet `comparison/results/benchmark.csv` aus, die `.\start.ps1 -Aktion Messen` erzeugt.
# Gemessen werden A-001 und A-003 in PostgreSQL und Neo4j, jeweils inklusive Ergebnisübertragung.
# `A-001-count` zählt dieselben erreichbaren Kurse und gibt eine Ergebniszeile zurück.
# Auch diese Zeit umfasst die gesamte Clientabfrage und ist keine reine Traversierungszeit.
# LE2, LE3.

# %% [markdown]
# ## **1) Daten laden**
#
# Pro Szenario, Datenbank und Abfrage liegen 20 gewertete Läufe vor. Ausgewertet wird der Median,
# dazu das 25. und 75. Perzentil als Streuung.

# %%
#-----------------------------------------------------------------------------
# Messdaten und Umgebung
#-----------------------------------------------------------------------------
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path.cwd() if (Path.cwd() / "src").exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT))
from src import config  # noqa: E402

raw = pd.read_csv(config.BENCHMARK_CSV)
environment = json.loads(config.ENVIRONMENT_JSON.read_text(encoding="utf-8"))
print(json.dumps(environment, indent=2))
print("Timeouts:", (raw["status"] == "timeout").sum())

# %% [markdown]
# ## **2) Kennzahlen pro Szenario**

# %%
#-----------------------------------------------------------------------------
# Median und Quartile
#-----------------------------------------------------------------------------
ok = raw[raw["status"] == "ok"]
summary = (
    ok.groupby(["series", "scenario", "depth", "width", "courses", "prerequisites", "recursion_depth",
                "query", "database"])
    .agg(rows=("result_rows", "first"), median_ms=("ms", "median"),
         q25_ms=("ms", lambda s: s.quantile(0.25)), q75_ms=("ms", lambda s: s.quantile(0.75)))
    .reset_index()
)
wide = summary.pivot_table(index=["series", "depth", "width", "courses", "recursion_depth", "query", "rows"],
                           columns="database", values="median_ms").reset_index()
wide["faktor_pg_zu_neo4j"] = wide["PostgreSQL"] / wide["Neo4j"]
wide.round(2)

# %%
#-----------------------------------------------------------------------------
# Tabelle fuer den Bericht (Markdown)
#-----------------------------------------------------------------------------
lines = ["| Reihe | Tiefe | Schritte | Kurse | Abfrage | Zeilen | PostgreSQL ms | Neo4j ms | Faktor |",
         "|---|---:|---:|---:|---|---:|---:|---:|---:|"]
for r in wide.sort_values(["series", "query", "depth", "courses"]).itertuples():
    lines.append(f"| {r.series} | {r.depth} | {r.recursion_depth} | {r.courses:,} | {r.query} | {int(r.rows):,} | "
                 f"{r.PostgreSQL:.2f} | {r.Neo4j:.2f} | {r.faktor_pg_zu_neo4j:.2f} |"
                 .replace(",", "'"))
table_md = "\n".join(lines)
(config.RESULTS_DIR / "benchmark-summary.md").write_text(table_md + "\n", encoding="utf-8")
print(table_md)

# %% [markdown]
# ## **3) K3 Skalierung**
#
# Links wächst die Tiefe mit Zusatzkanten, in der Mitte ohne Zusatzkanten (Tiefe gleich Rekursionsschritte),
# rechts die Anzahl Kurse pro Stufe bei Tiefe 10.

# %%
#-----------------------------------------------------------------------------
# Median mit Quartilen ueber Tiefe und Kurszahl
#-----------------------------------------------------------------------------
colors = {"PostgreSQL": "#336791", "Neo4j": "#018bff"}
titles = {"depth": "Tiefe mit Zusatzkanten", "chain": "Tiefe ohne Zusatzkanten", "width": "Kurse variiert"}
fig, axes = plt.subplots(len(config.BENCHMARK_QUERIES), 3, figsize=(15, 10), sharey="row")
for row, query_id in enumerate(config.BENCHMARK_QUERIES):
    for col, (series, x) in enumerate((("depth", "depth"), ("chain", "depth"), ("width", "courses"))):
        ax = axes[row, col]
        part = summary[(summary["series"] == series) & (summary["query"] == query_id)]
        for db, group in part.groupby("database"):
            group = group.sort_values(x)
            ax.plot(group[x], group["median_ms"], marker="o", label=db, color=colors[db])
            ax.fill_between(group[x], group["q25_ms"], group["q75_ms"], alpha=0.2, color=colors[db])
        ax.set_title(f"{query_id}, {titles[series]}")
        ax.set_xlabel("Anzahl Kurse" if series == "width" else "Tiefe (Stufen)")
        ax.set_ylabel("Median ms")
        ax.grid(alpha=0.3)
        ax.legend()
fig.tight_layout()
fig.savefig(config.RESULTS_DIR / "benchmark-k3.png", dpi=150)
plt.show()

# %% [markdown]
# ## **4) Verhältnis der Datenbanken**
#
# Faktor grösser 1 bedeutet, dass PostgreSQL langsamer ist als Neo4j.

# %%
#-----------------------------------------------------------------------------
# Faktor PostgreSQL zu Neo4j ueber die Tiefe
#-----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(6, 4))
for (series, query_id), group in wide[wide["series"].isin(["depth", "chain"])].groupby(["series", "query"]):
    style = "-" if series == "depth" else "--"
    ax.plot(group["depth"], group["faktor_pg_zu_neo4j"], style, marker="o", label=f"{query_id} {series}")
ax.axhline(1, color="grey", linestyle="--")
ax.set_xlabel("Tiefe (Stufen)")
ax.set_ylabel("Median PostgreSQL / Median Neo4j")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(config.RESULTS_DIR / "benchmark-faktor.png", dpi=150)
plt.show()

# %% [markdown]
# ## **5) Vollständige Ergebnisabfrage gegenüber Count-Abfrage**
#
# A-001 und A-001-count erreichen dieselbe Kursmenge. Die Count-Abfrage liefert nur die Anzahl,
# benötigt aber auch eine andere Ergebnisaufbereitung: Sortierung, Eigenschaften und Aggregation
# unterscheiden sich. Die Zeitdifferenz isoliert deshalb keine Übertragungszeit. Sie kann wegen
# Messstreuung auch negativ ausfallen, etwa bei PostgreSQL in width-d10-w20.

# %%
#-----------------------------------------------------------------------------
# Gesamte Clientzeiten und deren Differenz pro Datenbank
#-----------------------------------------------------------------------------
full = wide[wide["query"] == "A-001"].set_index(["series", "depth", "courses", "recursion_depth"])
count = wide[wide["query"] == "A-001-count"].set_index(["series", "depth", "courses", "recursion_depth"])
comparison = pd.DataFrame({
    "zeilen": full["rows"],
    "pg_count_ms": count["PostgreSQL"], "pg_differenz_ms": full["PostgreSQL"] - count["PostgreSQL"],
    "neo_count_ms": count["Neo4j"], "neo_differenz_ms": full["Neo4j"] - count["Neo4j"],
})
comparison["faktor_count"] = comparison["pg_count_ms"] / comparison["neo_count_ms"]
comparison.reset_index().sort_values(["series", "depth", "courses"]).round(2)

# %% [markdown]
# ## **6) Abbildung für den Bericht**
#
# A-001 inklusive Übertragung und A-001-count über die Tiefe, als Kette (durchgezogen) und mit
# Abkürzungen (gestrichelt).

# %%
#-----------------------------------------------------------------------------
# Zwei Panels: Kursliste und Count-Abfrage, jeweils gesamte Clientzeit
#-----------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
panels = (("A-001", "A-001 mit Kursliste"), ("A-001-count", "A-001-count mit einer Ergebniszeile"))
for ax, (query_id, title) in zip(axes, panels):
    for series, style, label in (("chain", "-", "Kette"), ("depth", "--", "Abkürzung")):
        part = summary[(summary["series"] == series) & (summary["query"] == query_id)]
        for db, group in part.groupby("database"):
            group = group.sort_values("depth")
            ax.plot(group["depth"], group["median_ms"], style, marker="o", color=colors[db], label=f"{db} {label}")
            ax.fill_between(group["depth"], group["q25_ms"], group["q75_ms"], alpha=0.15, color=colors[db])
    ax.set_title(title)
    ax.set_xlabel("Tiefe (Stufen)")
    ax.grid(alpha=0.3)
axes[0].set_ylabel("Median ms")
axes[0].legend()
fig.tight_layout()
fig.savefig(config.RESULTS_DIR / "benchmark-bericht.png", dpi=200)
plt.show()
