"""Uzasadnienie indeksów planami wykonania (EXPLAIN ANALYZE).

Dla każdego zapytania: usuwa indeks, mierzy plan, tworzy indeks, mierzy
ponownie. Wynik zapisuje do docs/wyniki/explain.md.

    python -m scripts.explain_indeksy
"""
import re
import sys

from app.config import ROOT
from app.db import pg_connect

PRZYPADKI = [
    {
        "nazwa": "E1 – historia wypożyczeń czytelnika (profil)",
        "indeks": "ix_rezerwacje_czytelnik_data",
        "ddl": "CREATE INDEX ix_rezerwacje_czytelnik_data ON rezerwacje (czytelnik_id, data_od DESC)",
        "zapytanie": """SELECT rezerwacja_id, egzemplarz_id, status, data_od, data_do
FROM rezerwacje
WHERE czytelnik_id = 42
ORDER BY data_od DESC
LIMIT 20""",
    },
    {
        "nazwa": "E2 – zaległe zwroty (indeks częściowy)",
        "indeks": "ix_rezerwacje_wypozyczone_termin",
        "ddl": "CREATE INDEX ix_rezerwacje_wypozyczone_termin ON rezerwacje (data_do) WHERE status = 'wypozyczona'",
        "zapytanie": """SELECT rezerwacja_id, czytelnik_id, egzemplarz_id, data_do
FROM rezerwacje
WHERE status = 'wypozyczona' AND data_do < CURRENT_DATE
ORDER BY data_do""",
    },
    {
        "nazwa": "E3 – płatności z ostatniego miesiąca (raport przychodu)",
        "indeks": "ix_platnosci_data",
        "ddl": "CREATE INDEX ix_platnosci_data ON platnosci (data_platnosci)",
        "zapytanie": """SELECT date_trunc('day', data_platnosci) AS dzien, sum(kwota)
FROM platnosci
WHERE data_platnosci >= date_trunc('month', CURRENT_DATE) - interval '1 month'
  AND data_platnosci <  date_trunc('month', CURRENT_DATE)
GROUP BY 1 ORDER BY 1""",
    },
]


def plan(conn, sql: str) -> str:
    wiersze = conn.execute("EXPLAIN (ANALYZE, BUFFERS, COSTS) " + sql).fetchall()
    return "\n".join(next(iter(w.values())) for w in wiersze)


def czas(plan_tekst: str) -> str:
    m = re.search(r"Execution Time: ([\d.]+) ms", plan_tekst)
    return f"{float(m.group(1)):.3f} ms" if m else "?"


def koszt(plan_tekst: str) -> str:
    m = re.search(r"cost=[\d.]+\.\.([\d.]+)", plan_tekst)
    return m.group(1) if m else "?"


def main() -> int:
    wynik = ["# Plany wykonania – uzasadnienie indeksów", "",
             "Każde zapytanie zmierzono bez indeksu i z indeksem (`EXPLAIN (ANALYZE, BUFFERS)`).", ""]
    with pg_connect(autocommit=True) as conn:
        n = conn.execute("SELECT (SELECT count(*) FROM rezerwacje) AS r, (SELECT count(*) FROM platnosci) AS p").fetchone()
        wynik += [f"Rozmiar danych: rezerwacje = {n['r']} wierszy, platnosci = {n['p']} wierszy.", ""]
        podsumowanie = ["| Zapytanie | Koszt bez indeksu | Koszt z indeksem | Czas bez | Czas z |",
                        "|---|---|---|---|---|"]
        for p in PRZYPADKI:
            conn.execute(f"DROP INDEX IF EXISTS {p['indeks']}")
            conn.execute("ANALYZE rezerwacje; ANALYZE platnosci")
            plan(conn, p["zapytanie"])                     # rozgrzanie cache
            bez = plan(conn, p["zapytanie"])
            conn.execute(p["ddl"])
            conn.execute("ANALYZE rezerwacje; ANALYZE platnosci")
            plan(conn, p["zapytanie"])
            z = plan(conn, p["zapytanie"])
            podsumowanie.append(f"| {p['nazwa']} | {koszt(bez)} | {koszt(z)} | {czas(bez)} | {czas(z)} |")
            wynik += [f"## {p['nazwa']}", "", f"Indeks: `{p['ddl']}`", "", "```sql", p["zapytanie"], "```", "",
                      "**Bez indeksu:**", "", "```", bez, "```", "", "**Z indeksem:**", "", "```", z, "```", ""]
            print(f"{p['nazwa']}: koszt {koszt(bez)} -> {koszt(z)}, czas {czas(bez)} -> {czas(z)}")
    wynik[4:4] = podsumowanie + [""]
    cel = ROOT / "docs" / "wyniki" / "explain.md"
    cel.parent.mkdir(parents=True, exist_ok=True)
    cel.write_text("\n".join(wynik), encoding="utf-8")
    print(f"Zapisano {cel.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
