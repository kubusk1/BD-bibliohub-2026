"""Synchronizacja SQL -> MongoDB i Neo4j przez tabelę outbox.

Zasada działania (wzorzec Transactional Outbox):
 1. Wyzwalacze w PostgreSQL dopisują zdarzenie do `outbox` w TEJ SAMEJ
    transakcji co zmiana danych – albo zapisze się jedno i drugie, albo nic.
 2. Ten proces co kilka sekund pobiera nieprzetworzone zdarzenia
    (FOR UPDATE SKIP LOCKED – można uruchomić kilka procesów), w kolejności
    outbox_id, i zapisuje je w MongoDB i Neo4j.
 3. Zapisy są IDEMPOTENTNE (MongoDB: upsert po outbox_id, Neo4j: MERGE po
    rezerwacja_id / identyfikatorach), więc ponowienie po awarii nie tworzy
    duplikatów (dostarczanie "co najmniej raz").
 4. Błąd (np. Neo4j niedostępny) -> proby+1, ostatni_blad, ponowienie z
    wykładniczym odstępem; przetwarzanie zatrzymuje się na tym zdarzeniu,
    żeby zachować kolejność. Po SYNC_MAX_PROB próbach zdarzenie trafia do
    widoku v_outbox_problemy (wymaga interwencji / skryptu uzgodnij.py).

Uruchomienie:
    python -m app.sync            # pętla
    python -m app.sync --raz      # jedna partia i koniec
"""
import argparse
import sys
import time
from datetime import datetime

from bson import Int64

from app import config
from app.db import mongo_db, neo4j_driver, pg_connect

MAPA_TYPOW_MONGO = {
    "REZERWACJA_UTWORZONA": "rezerwacja",
    "WYPOZYCZENIE": "wypozyczenie",
    "ZWROT": "zwrot",
    "ANULOWANIE": "anulowanie",
}

CY_REZERWACJA = """
MERGE (c:Czytelnik {czytelnik_id: $czytelnik_id})
MERGE (p:Publikacja {publikacja_id: $publikacja_id})
MERGE (c)-[r:ZAREZERWOWAL {rezerwacja_id: $rezerwacja_id}]->(p)
SET r.data_od = date($data_od), r.data_do = date($data_do)
"""

CY_WYPOZYCZENIE = """
MERGE (c:Czytelnik {czytelnik_id: $czytelnik_id})
MERGE (p:Publikacja {publikacja_id: $publikacja_id})
WITH c, p
OPTIONAL MATCH (c)-[z:ZAREZERWOWAL {rezerwacja_id: $rezerwacja_id}]->()
DELETE z
WITH DISTINCT c, p
MERGE (c)-[w:WYPOZYCZYL {rezerwacja_id: $rezerwacja_id}]->(p)
SET w.data = date($data_od), w.dni = duration.inDays(date($data_od), date($data_do)).days, w.zwrocono = false
"""

CY_ZWROT = """
MERGE (c:Czytelnik {czytelnik_id: $czytelnik_id})
MERGE (p:Publikacja {publikacja_id: $publikacja_id})
MERGE (c)-[w:WYPOZYCZYL {rezerwacja_id: $rezerwacja_id}]->(p)
SET w.data = date($data_od), w.dni = duration.inDays(date($data_od), date($data_zwrotu)).days, w.zwrocono = true
"""

CY_ANULOWANIE = """
MATCH ()-[z:ZAREZERWOWAL {rezerwacja_id: $rezerwacja_id}]->()
DELETE z
"""

CY_CZYTELNIK = """
MERGE (c:Czytelnik {czytelnik_id: $czytelnik_id})
SET c.imie = $imie, c.nazwisko = $nazwisko, c.typ = $typ
"""

CY_ADRES = """
MERGE (c:Czytelnik {czytelnik_id: $czytelnik_id})
WITH c
MATCH (m:Miasto {miasto_id: $miasto_id})
OPTIONAL MATCH (c)-[stary:MIESZKA_W]->(inne:Miasto) WHERE inne <> m
DELETE stary
WITH DISTINCT c, m
MERGE (c)-[:MIESZKA_W]->(m)
"""

CY_PUBLIKACJA = """
MERGE (p:Publikacja {publikacja_id: $publikacja_id})
SET p.tytul = $tytul, p.typ = $typ, p.rok = $rok_wydania
"""

CY_ZASOBY = """
MERGE (p:Publikacja {publikacja_id: $publikacja_id})
WITH p
OPTIONAL MATCH (:Filia)-[stara:POSIADA]->(p)
DELETE stara
WITH DISTINCT p
UNWIND $zasoby AS z
MATCH (f:Filia {filia_id: z.filia_id})
MERGE (f)-[r:POSIADA]->(p)
SET r.liczba_egz = z.liczba_egz
"""


def _neo4j_write(cypher: str, **params) -> None:
    neo4j_driver().execute_query(cypher, params, database_=config.NEO4J_DATABASE)


def obsluz_zdarzenie(zd: dict, conn) -> None:
    """Przenosi jedno zdarzenie outbox do MongoDB i Neo4j (idempotentnie)."""
    typ, p = zd["typ_zdarzenia"], zd["payload"]

    if typ in MAPA_TYPOW_MONGO:
        # MongoDB: dziennik zdarzeń – upsert po outbox_id
        mongo_db().zdarzenia.update_one(
            {"outbox_id": Int64(zd["outbox_id"])},
            {"$setOnInsert": {"typ": MAPA_TYPOW_MONGO[typ], "ts": zd["utworzono"],
                              "czytelnik_id": p["czytelnik_id"], "publikacja_id": p["publikacja_id"],
                              "zrodlo": "sync", "dane": {"rezerwacja_id": p["rezerwacja_id"],
                                                         "filia_id": p["filia_id"], "status": p["status"]}}},
            upsert=True)
        # Neo4j: relacje czytelnik -> publikacja
        cypher = {"REZERWACJA_UTWORZONA": CY_REZERWACJA, "WYPOZYCZENIE": CY_WYPOZYCZENIE,
                  "ZWROT": CY_ZWROT, "ANULOWANIE": CY_ANULOWANIE}[typ]
        _neo4j_write(cypher, **{k: p.get(k) for k in ("czytelnik_id", "publikacja_id", "rezerwacja_id",
                                                       "data_od", "data_do", "data_zwrotu")})

    elif typ == "CZYTELNIK_ZAPISANY":
        _neo4j_write(CY_CZYTELNIK, czytelnik_id=p["czytelnik_id"], imie=p["imie"],
                     nazwisko=p["nazwisko"], typ=p["typ"])

    elif typ == "ADRES_ZAPISANY":
        if p["rodzaj"] == "zamieszkania":
            _neo4j_write(CY_ADRES, czytelnik_id=p["czytelnik_id"], miasto_id=p["miasto_id"])

    elif typ == "PUBLIKACJA_ZAPISANA":
        _neo4j_write(CY_PUBLIKACJA, publikacja_id=p["publikacja_id"], tytul=p["tytul"],
                     typ=p["typ"], rok_wydania=p["rok_wydania"])
        # opis w MongoDB tworzy aplikacja; tu tylko utrzymujemy zgodność pól wspólnych
        mongo_db().publikacje.update_one(
            {"sql_id": p["publikacja_id"]},
            {"$set": {"tytul": p["tytul"], "rok_wydania": p["rok_wydania"],
                      "zaktualizowano": datetime.now().astimezone()}})

    elif typ == "ZASOB_FILII_ZMIENIONY":
        # stan docelowy liczymy z SQL (źródło prawdy) – odporne na kolejność i powtórzenia
        zasoby = conn.execute(
            """SELECT filia_id, count(*) AS liczba_egz FROM egzemplarze
               WHERE publikacja_id = %s AND status <> 'wycofany' GROUP BY filia_id""",
            (p["publikacja_id"],)).fetchall()
        _neo4j_write(CY_ZASOBY, publikacja_id=p["publikacja_id"], zasoby=zasoby)

    else:
        raise ValueError(f"Nieznany typ zdarzenia: {typ}")


def przetworz_partie(limit: int = 200) -> dict:
    """Przetwarza jedną partię zdarzeń. Zwraca statystyki."""
    wynik = {"pobrano": 0, "przetworzono": 0, "blad": None}
    with pg_connect() as conn:
        with conn.transaction():
            zdarzenia = conn.execute(
                """SELECT * FROM outbox
                   WHERE przetworzono IS NULL AND proby < %s
                   ORDER BY outbox_id
                   LIMIT %s
                   FOR UPDATE SKIP LOCKED""",
                (config.SYNC_MAX_PROB, limit)).fetchall()
            wynik["pobrano"] = len(zdarzenia)
            teraz = conn.execute("SELECT now() AS t").fetchone()["t"]
            for zd in zdarzenia:
                if zd["nastepna_proba"] and zd["nastepna_proba"] > teraz:
                    break                      # czekamy na ponowienie – zachowujemy kolejność
                try:
                    obsluz_zdarzenie(zd, conn)
                except Exception as ex:        # noqa: BLE001 – zapisujemy każdy błąd
                    conn.execute(
                        """UPDATE outbox
                           SET proby = proby + 1,
                               ostatni_blad = %s,
                               nastepna_proba = now() + make_interval(secs => least(300, power(2, proby + 1)))
                           WHERE outbox_id = %s""",
                        (f"{type(ex).__name__}: {ex}"[:2000], zd["outbox_id"]))
                    wynik["blad"] = f"outbox_id={zd['outbox_id']}: {type(ex).__name__}: {ex}"
                    break
                conn.execute("UPDATE outbox SET przetworzono = now(), ostatni_blad = NULL WHERE outbox_id = %s",
                             (zd["outbox_id"],))
                wynik["przetworzono"] += 1
    return wynik


def stan_kolejki() -> dict:
    with pg_connect() as conn:
        return conn.execute(
            """SELECT count(*) FILTER (WHERE przetworzono IS NULL)                      AS oczekuje,
                      count(*) FILTER (WHERE przetworzono IS NULL AND proby > 0)        AS z_bledami,
                      count(*) FILTER (WHERE przetworzono IS NULL AND proby >= %s)      AS martwe,
                      count(*) FILTER (WHERE przetworzono IS NOT NULL)                  AS przetworzone
               FROM outbox""", (config.SYNC_MAX_PROB,)).fetchone()


def main() -> int:
    ap = argparse.ArgumentParser(description="Proces synchronizacji outbox -> MongoDB, Neo4j")
    ap.add_argument("--raz", action="store_true", help="przetwórz zaległe zdarzenia i zakończ")
    args = ap.parse_args()
    print(f"Synchronizacja outbox (co {config.SYNC_INTERWAL_S}s). Ctrl+C kończy.")
    while True:
        w = przetworz_partie()
        if w["przetworzono"] or w["blad"]:
            print(f"[{datetime.now():%H:%M:%S}] przetworzono {w['przetworzono']}/{w['pobrano']}"
                  + (f" | BŁĄD: {w['blad']}" if w["blad"] else ""))
        if args.raz and (w["blad"] or w["przetworzono"] == 0):
            print("Stan kolejki:", stan_kolejki())
            return 0 if not w["blad"] else 1
        if not args.raz:
            time.sleep(config.SYNC_INTERWAL_S if w["przetworzono"] == 0 or w["blad"] else 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
