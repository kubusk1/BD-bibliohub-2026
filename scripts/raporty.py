"""Uruchamia wszystkie zapytania raportowe we wszystkich bazach i zapisuje
wyniki do docs/wyniki/{sql,mongo,neo4j}.md (z nich korzysta raport PDF).

    python -m scripts.raporty
"""
import json
import sys
from datetime import date, datetime
from decimal import Decimal

from app import mongo_zapytania as mq
from app.config import ROOT
from app.db import mongo_db, neo4j_query, pg_query
from app.zapytania import cypher, sql_raporty

KATALOG = ROOT / "docs" / "wyniki"
MAKS_WIERSZY = 12


def _wartosc(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, Decimal):
        return f"{v:.2f}" if v != v.to_integral() else str(int(v))
    if isinstance(v, float):
        return f"{v:.2f}" if v != int(v) else str(int(v))
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (list, dict)):
        v = json.dumps(v, ensure_ascii=False, default=str)
    s = str(v).replace("|", "/").replace("\n", " ")
    return s if len(s) <= 90 else s[:87] + "..."


def tabela_md(wiersze: list[dict]) -> str:
    if not wiersze:
        return "_(brak wierszy)_"
    kolumny = list(wiersze[0].keys())
    linie = ["| " + " | ".join(kolumny) + " |", "|" + "---|" * len(kolumny)]
    for w in wiersze[:MAKS_WIERSZY]:
        linie.append("| " + " | ".join(_wartosc(w.get(k)) for k in kolumny) + " |")
    if len(wiersze) > MAKS_WIERSZY:
        linie.append(f"\n_… pokazano {MAKS_WIERSZY} z {len(wiersze)} wierszy_")
    return "\n".join(linie)


def tabela_md_wszystkie(wiersze: list[dict]) -> str:
    global MAKS_WIERSZY
    stare, MAKS_WIERSZY = MAKS_WIERSZY, 10_000
    try:
        return tabela_md(wiersze)
    finally:
        MAKS_WIERSZY = stare


def parametry_przykladowe() -> dict:
    """Dobiera sensowne parametry do zapytań Cypher na podstawie danych w SQL/MongoDB."""
    czyt = pg_query("""SELECT czytelnik_id FROM rezerwacje WHERE status IN ('wypozyczona','zwrocona')
                       GROUP BY czytelnik_id ORDER BY count(*) DESC, czytelnik_id LIMIT 3 OFFSET 2""")[0]["czytelnik_id"]
    top = pg_query("""SELECT e.publikacja_id FROM rezerwacje r JOIN egzemplarze e USING (egzemplarz_id)
                      WHERE r.status IN ('wypozyczona','zwrocona')
                      GROUP BY e.publikacja_id ORDER BY count(*) DESC, 1 LIMIT 2""")
    autorzy = [a["autor_id"] for a in mongo_db().publikacje.aggregate([
        {"$match": {"dziedziny.0": "informatyka", "autorzy.1": {"$exists": True}}},
        {"$sort": {"sql_id": 1}}, {"$unwind": "$autorzy"}, {"$project": {"_id": 0, "autor_id": "$autorzy.autor_id"}}])]
    return {"czytelnik_id": czyt, "publikacja_id": top[0]["publikacja_id"],
            "koszyk": [top[0]["publikacja_id"], top[1]["publikacja_id"]], "limit": 8,
            "autor_a": autorzy[0] if autorzy else 1, "autor_b": autorzy[-1] if autorzy else 2}


def uruchom_sql() -> list[dict]:
    wyniki = []
    for nazwa, z in sql_raporty().items():
        wyniki.append({**z, "wiersze": pg_query(z["zapytanie"])})
    return wyniki


def uruchom_mongo() -> list[dict]:
    wyniki = []
    for nazwa, (opis, funkcja) in mq.AGREGACJE.items():
        w = funkcja()
        if isinstance(w, dict):     # $facet – każda faseta osobno
            for faseta, wiersze in w.items():
                wyniki.append({"nazwa": f"{nazwa}.{faseta}", "opis": f"{opis} – faseta {faseta}", "wiersze": wiersze})
        else:
            wyniki.append({"nazwa": nazwa, "opis": opis, "wiersze": w})
    przyklady = [
        ("szukaj_ksiazki", "Wyszukiwarka: książki w twardej oprawie, co najmniej 300 stron",
         {"typ": "ksiazka", "oprawa": "twarda", "min_stron": 300}),
        ("szukaj_ebooki", "Wyszukiwarka: e-booki w formacie EPUB bez DRM", {"typ": "ebook", "format": "epub", "drm": False}),
        ("szukaj_tekst", "Wyszukiwarka pełnotekstowa: „bazy danych”", {"q": "bazy danych"}),
    ]
    for nazwa, opis, f in przyklady:
        wiersze = [{"sql_id": d["sql_id"], "tytul": d["tytul"], "typ": d["typ"], "rok": d["rok_wydania"],
                    **({"trafnosc": round(d["score"], 2)} if "score" in d else {}),
                    "parametry": {k: v for k, v in d["parametry"].items() if k in
                                  ("oprawa", "liczba_stron", "wydawnictwo", "formaty", "drm", "licencja")}}
                   for d in mq.szukaj(limit=6, **f)]
        wyniki.append({"nazwa": nazwa, "opis": f"{opis} – filtr: {json.dumps(mq.zbuduj_filtr(**f), ensure_ascii=False)}",
                       "wiersze": wiersze})
    return wyniki


def uruchom_neo4j() -> tuple[list[dict], dict]:
    param = parametry_przykladowe()
    wyniki = []
    for nazwa, z in cypher().items():
        wyniki.append({**z, "wiersze": neo4j_query(z["zapytanie"], **param)})
    return wyniki, param


def zapisz(plik: str, tytul: str, wyniki: list[dict], wstep: str = "") -> None:
    linie = [f"# {tytul}", "", f"_Wygenerowano: {datetime.now():%Y-%m-%d %H:%M}_", ""]
    if wstep:
        linie += [wstep, ""]
    for w in wyniki:
        linie += [f"## {w['nazwa']}", "", w.get("opis", ""), "", tabela_md(w["wiersze"]), ""]
    KATALOG.mkdir(parents=True, exist_ok=True)
    (KATALOG / plik).write_text("\n".join(linie), encoding="utf-8")
    print(f"  zapisano docs/wyniki/{plik} ({len(wyniki)} zapytań)")


def licznosci() -> list[dict]:
    wiersze = []
    for t in ["czytelnicy", "adresy", "publikacje", "egzemplarze", "rezerwacje", "wypozyczenia",
              "pozycje_wypozyczen", "kary", "platnosci", "outbox"]:
        wiersze.append({"baza": "PostgreSQL", "obiekt": t, "liczba": pg_query(f"SELECT count(*) AS n FROM {t}")[0]["n"]})
    for k in ["publikacje", "recenzje", "zdarzenia"]:
        wiersze.append({"baza": "MongoDB", "obiekt": k, "liczba": mongo_db()[k].count_documents({})})
    try:
        for r in neo4j_query("MATCH (n) RETURN labels(n)[0] AS obiekt, count(*) AS liczba ORDER BY obiekt"):
            wiersze.append({"baza": "Neo4j", "obiekt": f"(:{r['obiekt']})", "liczba": r["liczba"]})
        for r in neo4j_query("MATCH ()-[r]->() RETURN type(r) AS obiekt, count(*) AS liczba ORDER BY obiekt"):
            wiersze.append({"baza": "Neo4j", "obiekt": f"[:{r['obiekt']}]", "liczba": r["liczba"]})
    except Exception as ex:  # noqa: BLE001
        print(f"  ! Neo4j niedostępny przy liczeniu węzłów: {type(ex).__name__}")
    return wiersze


def main() -> int:
    print("Uruchamianie zapytań raportowych...")
    KATALOG.mkdir(parents=True, exist_ok=True)
    (KATALOG / "licznosci.md").write_text("# Liczności\n\n## licznosci\n\n" + tabela_md_wszystkie(licznosci()),
                                          encoding="utf-8")
    zapisz("sql.md", "Wyniki zapytań – PostgreSQL", uruchom_sql())
    zapisz("mongo.md", "Wyniki agregacji – MongoDB", uruchom_mongo())
    try:
        wyniki, param = uruchom_neo4j()
        zapisz("neo4j.md", "Wyniki zapytań – Neo4j", wyniki,
               "Parametry: " + ", ".join(f"`{k}` = {v}" for k, v in param.items()))
    except Exception as ex:  # noqa: BLE001
        print(f"  ! Neo4j: {type(ex).__name__}: {ex} – pominięto (uruchom Neo4j i powtórz)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
