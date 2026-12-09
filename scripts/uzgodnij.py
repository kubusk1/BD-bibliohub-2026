"""Uzgadnianie (rekoncyliacja) Neo4j i MongoDB ze źródłem prawdy (SQL).

Druga linia obrony obok outboxa: wykrywa i naprawia rozbieżności, które
mogły powstać poza mechanizmem outbox (np. odtworzenie Neo4j z kopii,
ręczna zmiana, zdarzenie w stanie "martwym", recenzja zapisana w MongoDB
przy niedostępnym Neo4j).

    python -m scripts.uzgodnij            # tylko raport rozbieżności
    python -m scripts.uzgodnij --napraw   # raport + naprawa
"""
import argparse
import sys
from collections import defaultdict
from datetime import date

from app.db import mongo_db, neo4j_query, pg_query
from app.sync import CY_ZASOBY


def _roznica(nazwa: str, wzorzec: set, kopia: set) -> tuple[set, set]:
    brak, nadmiar = wzorzec - kopia, kopia - wzorzec
    status = "OK" if not brak and not nadmiar else f"brakuje {len(brak)}, nadmiarowych {len(nadmiar)}"
    print(f"  {nazwa:38s} SQL/źródło={len(wzorzec):6d}  kopia={len(kopia):6d}  -> {status}")
    return brak, nadmiar


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--napraw", action="store_true")
    args = ap.parse_args()
    print("Porównanie z bazą SQL (źródło prawdy):")

    # ---------------------------------------------------------- węzły
    czyt_sql = {r["czytelnik_id"]: r for r in pg_query(
        """SELECT c.czytelnik_id, c.imie, c.nazwisko, c.typ, a.miasto_id
           FROM czytelnicy c LEFT JOIN adresy a ON a.czytelnik_id = c.czytelnik_id AND a.rodzaj = 'zamieszkania'""")}
    czyt_neo = {r["id"] for r in neo4j_query("MATCH (c:Czytelnik) RETURN c.czytelnik_id AS id")}
    brak_c, _ = _roznica("Neo4j: węzły Czytelnik", set(czyt_sql), czyt_neo)

    pub_sql = {r["publikacja_id"]: r for r in pg_query("SELECT publikacja_id, tytul, typ, rok_wydania FROM publikacje")}
    pub_neo = {r["id"] for r in neo4j_query("MATCH (p:Publikacja) RETURN p.publikacja_id AS id")}
    brak_p, _ = _roznica("Neo4j: węzły Publikacja", set(pub_sql), pub_neo)
    pub_mongo = set(mongo_db().publikacje.distinct("sql_id"))
    brak_pm, nadm_pm = _roznica("MongoDB: dokumenty publikacje", set(pub_sql), pub_mongo)

    # ---------------------------------------------------------- relacje
    wyp_sql = {r["rezerwacja_id"]: r for r in pg_query(
        """SELECT r.rezerwacja_id, r.czytelnik_id, e.publikacja_id, r.data_od, r.data_do, r.data_zwrotu, r.status
           FROM rezerwacje r JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
           WHERE r.status IN ('wypozyczona', 'zwrocona')""")}
    wyp_neo = {r["id"] for r in neo4j_query("MATCH ()-[w:WYPOZYCZYL]->() RETURN w.rezerwacja_id AS id")}
    brak_w, nadm_w = _roznica("Neo4j: relacje WYPOZYCZYL", set(wyp_sql), wyp_neo)

    rez_sql = {r["rezerwacja_id"]: r for r in pg_query(
        """SELECT r.rezerwacja_id, r.czytelnik_id, e.publikacja_id, r.data_od, r.data_do
           FROM rezerwacje r JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
           WHERE r.status = 'zarezerwowana'""")}
    rez_neo = {r["id"] for r in neo4j_query("MATCH ()-[z:ZAREZERWOWAL]->() RETURN z.rezerwacja_id AS id")}
    brak_r, nadm_r = _roznica("Neo4j: relacje ZAREZERWOWAL", set(rez_sql), rez_neo)

    zasoby_sql = {(r["filia_id"], r["publikacja_id"]): r["n"] for r in pg_query(
        """SELECT filia_id, publikacja_id, count(*) AS n FROM egzemplarze
           WHERE status <> 'wycofany' GROUP BY filia_id, publikacja_id""")}
    zasoby_neo = {(r["f"], r["p"]): r["n"] for r in neo4j_query(
        "MATCH (f:Filia)-[r:POSIADA]->(p:Publikacja) RETURN f.filia_id AS f, p.publikacja_id AS p, r.liczba_egz AS n")}
    zle_zasoby = {k[1] for k in set(zasoby_sql) | set(zasoby_neo) if zasoby_sql.get(k) != zasoby_neo.get(k)}
    print(f"  {'Neo4j: relacje POSIADA (liczba egz.)':38s} publikacji z rozbieżnością: {len(zle_zasoby)}")

    # OCENIL – źródłem są recenzje w MongoDB
    oceny_mongo = {(r["czytelnik_id"], r["publikacja_id"]): r["ocena"]
                   for r in mongo_db().recenzje.find({}, {"_id": 0, "czytelnik_id": 1, "publikacja_id": 1, "ocena": 1})}
    oceny_neo = {(r["c"], r["p"]): r["o"] for r in neo4j_query(
        "MATCH (c:Czytelnik)-[o:OCENIL]->(p:Publikacja) RETURN c.czytelnik_id AS c, p.publikacja_id AS p, o.ocena AS o")}
    brak_o = {k for k, v in oceny_mongo.items() if oceny_neo.get(k) != v}
    nadm_o = set(oceny_neo) - set(oceny_mongo)
    print(f"  {'Neo4j: relacje OCENIL (wg MongoDB)':38s} brakujących/różnych {len(brak_o)}, nadmiarowych {len(nadm_o)}")

    if brak_pm or nadm_pm:
        print(f"  ! MongoDB: brak opisu dla publikacji {sorted(brak_pm)[:10]} – opis musi dodać katalogujący")

    if not args.napraw:
        print("\nTryb raportu. Uruchom z --napraw, aby usunąć rozbieżności w Neo4j.")
        return 0

    print("\nNaprawa Neo4j...")
    if brak_c:
        neo4j_query("""UNWIND $w AS x MERGE (c:Czytelnik {czytelnik_id: x.czytelnik_id})
                       SET c.imie = x.imie, c.nazwisko = x.nazwisko, c.typ = x.typ
                       WITH c, x MATCH (m:Miasto {miasto_id: x.miasto_id}) MERGE (c)-[:MIESZKA_W]->(m)""",
                    w=[czyt_sql[i] for i in brak_c])
    if brak_p:
        neo4j_query("""UNWIND $w AS x MERGE (p:Publikacja {publikacja_id: x.publikacja_id})
                       SET p.tytul = x.tytul, p.typ = x.typ, p.rok = x.rok_wydania""",
                    w=[pub_sql[i] for i in brak_p])
    if brak_w:
        neo4j_query("""UNWIND $w AS x
                       MATCH (c:Czytelnik {czytelnik_id: x.czytelnik_id}), (p:Publikacja {publikacja_id: x.publikacja_id})
                       MERGE (c)-[r:WYPOZYCZYL {rezerwacja_id: x.rezerwacja_id}]->(p)
                       SET r.data = x.data_od, r.dni = x.dni, r.zwrocono = x.zwrocono""",
                    w=[{**wyp_sql[i], "dni": ((wyp_sql[i]["data_zwrotu"] or date.today()) - wyp_sql[i]["data_od"]).days,
                        "zwrocono": wyp_sql[i]["status"] == "zwrocona"} for i in brak_w])
    if nadm_w:
        neo4j_query("MATCH ()-[r:WYPOZYCZYL]->() WHERE r.rezerwacja_id IN $ids DELETE r", ids=list(nadm_w))
    if brak_r:
        neo4j_query("""UNWIND $w AS x
                       MATCH (c:Czytelnik {czytelnik_id: x.czytelnik_id}), (p:Publikacja {publikacja_id: x.publikacja_id})
                       MERGE (c)-[r:ZAREZERWOWAL {rezerwacja_id: x.rezerwacja_id}]->(p)
                       SET r.data_od = x.data_od, r.data_do = x.data_do""", w=[rez_sql[i] for i in brak_r])
    if nadm_r:
        neo4j_query("MATCH ()-[r:ZAREZERWOWAL]->() WHERE r.rezerwacja_id IN $ids DELETE r", ids=list(nadm_r))
    zasoby_wg_pub = defaultdict(list)
    for (f, p), n in zasoby_sql.items():
        zasoby_wg_pub[p].append({"filia_id": f, "liczba_egz": n})
    for p in zle_zasoby:
        neo4j_query(CY_ZASOBY, publikacja_id=p, zasoby=zasoby_wg_pub.get(p, []))
    if brak_o:
        neo4j_query("""UNWIND $w AS x
                       MATCH (c:Czytelnik {czytelnik_id: x.c}), (p:Publikacja {publikacja_id: x.p})
                       MERGE (c)-[r:OCENIL]->(p) SET r.ocena = x.o""",
                    w=[{"c": c, "p": p, "o": oceny_mongo[(c, p)]} for c, p in brak_o])
    if nadm_o:
        neo4j_query("""UNWIND $w AS x MATCH (:Czytelnik {czytelnik_id: x.c})-[r:OCENIL]->(:Publikacja {publikacja_id: x.p})
                       DELETE r""", w=[{"c": c, "p": p} for c, p in nadm_o])
    print("Naprawiono. Uruchom ponownie bez --napraw, aby sprawdzić wynik.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
