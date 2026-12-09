"""Scenariusz demonstracyjny na prezentację (krok po kroku, z komentarzem).

    python -m scripts.demo

Pokazuje: transakcję wypożyczenia, wycofanie całej transakcji przy błędzie,
blokadę nakładających się rezerwacji (EXCLUDE), outbox + synchronizację,
awarię Neo4j i powrót do spójności, zwrot z karą i funkcje przekrojowe.
Każdy krok czeka na Enter (pomiń: --bez-pauz).
"""
import argparse
import json
import sys
from datetime import date, timedelta

from neo4j import GraphDatabase

from app import sync, uslugi
from app.db import mongo_db, neo4j_query, pg_connect, pg_query

PAUZY = True


def krok(tytul: str) -> None:
    print("\n" + "=" * 78 + f"\n{tytul}\n" + "=" * 78)
    if PAUZY:
        input("[Enter] ")


def pokaz(obj) -> None:
    print(json.dumps(obj, default=str, ensure_ascii=False, indent=2)[:2500])


def znajdz_dane():
    """Wybiera czytelnika-studenta i 2 wolne egzemplarze w jednej filii."""
    w = pg_query("""
        SELECT c.czytelnik_id, e.filia_id, array_agg(e.egzemplarz_id ORDER BY e.egzemplarz_id) AS egz
        FROM czytelnicy c
        CROSS JOIN LATERAL (
            SELECT e.* FROM egzemplarze e
            JOIN adresy a ON a.czytelnik_id = c.czytelnik_id AND a.rodzaj = 'zamieszkania'
            JOIN filie f ON f.filia_id = e.filia_id AND f.miasto_id = a.miasto_id
            WHERE e.status = 'dostepny'
              AND NOT EXISTS (SELECT 1 FROM rezerwacje r WHERE r.egzemplarz_id = e.egzemplarz_id
                              AND r.status IN ('zarezerwowana', 'wypozyczona'))
            ORDER BY e.egzemplarz_id LIMIT 3) e
        WHERE c.typ = 'student' AND c.aktywny
          AND (SELECT count(*) FROM rezerwacje r WHERE r.czytelnik_id = c.czytelnik_id
               AND r.status IN ('zarezerwowana', 'wypozyczona')) < 5
        GROUP BY c.czytelnik_id, e.filia_id
        HAVING count(*) = 3
        ORDER BY c.czytelnik_id LIMIT 1""")[0]
    inna_filia = pg_query("SELECT egzemplarz_id FROM egzemplarze WHERE filia_id <> %s AND status = 'dostepny' LIMIT 1",
                          (w["filia_id"],))[0]["egzemplarz_id"]
    return w["czytelnik_id"], w["filia_id"], w["egz"], inna_filia


def main() -> int:
    global PAUZY
    ap = argparse.ArgumentParser()
    ap.add_argument("--bez-pauz", action="store_true")
    PAUZY = not ap.parse_args().bez_pauz

    czytelnik, filia, egz, obcy = znajdz_dane()
    print(f"Czytelnik {czytelnik}, filia {filia}, wolne egzemplarze {egz}, egzemplarz z innej filii {obcy}")

    # 1 -------------------------------------------------------------------------
    krok("1. Wypożyczenie 2 egzemplarzy = jedna transakcja (fn_wypozycz)")
    wynik = uslugi.wypozycz(czytelnik, filia, egz[:2], dni=14)
    pokaz(wynik)
    print("Status egzemplarzy po wypożyczeniu (ustawił wyzwalacz):")
    pokaz(pg_query("SELECT egzemplarz_id, status FROM egzemplarze WHERE egzemplarz_id = ANY(%s)", (egz[:2],)))

    # 2 -------------------------------------------------------------------------
    krok("2. Błąd w drugiej pozycji -> ROLLBACK całej transakcji")
    przed = pg_query("SELECT (SELECT count(*) FROM wypozyczenia) w, (SELECT count(*) FROM rezerwacje) r, "
                     "(SELECT count(*) FROM outbox) o")[0]
    try:
        uslugi.wypozycz(czytelnik, filia, [egz[2], obcy])
    except uslugi.BladBiznesowy as ex:
        print("Baza odrzuciła operację:", ex)
    po = pg_query("SELECT (SELECT count(*) FROM wypozyczenia) w, (SELECT count(*) FROM rezerwacje) r, "
                  "(SELECT count(*) FROM outbox) o")[0]
    print(f"Wypożyczenia: {przed['w']} -> {po['w']}, rezerwacje: {przed['r']} -> {po['r']}, outbox: {przed['o']} -> {po['o']}")
    print("Status pierwszego egzemplarza:", pg_query("SELECT status FROM egzemplarze WHERE egzemplarz_id=%s", (egz[2],))[0])

    # 3 -------------------------------------------------------------------------
    krok("3. Ten sam egzemplarz w nakładającym się terminie -> EXCLUDE")
    try:
        with pg_connect() as conn:
            conn.execute("""INSERT INTO rezerwacje (egzemplarz_id, czytelnik_id, data_od, data_do)
                            VALUES (%s, %s, CURRENT_DATE + 3, CURRENT_DATE + 10)""", (egz[0], czytelnik))
    except Exception as ex:  # noqa: BLE001
        print(f"{type(ex).__name__}: {ex}")

    # 4 -------------------------------------------------------------------------
    krok("4. Outbox: zdarzenia czekają na przeniesienie do MongoDB i Neo4j")
    pokaz(pg_query("SELECT outbox_id, typ_zdarzenia, agregat_id, przetworzono FROM outbox "
                   "WHERE przetworzono IS NULL ORDER BY outbox_id"))

    # 5 -------------------------------------------------------------------------
    krok("5. Awaria: Neo4j niedostępny (zły port) – synchronizacja się nie udaje")
    prawdziwy = sync.neo4j_driver
    zly = GraphDatabase.driver("bolt://localhost:1", auth=("neo4j", "x"), connection_timeout=2,
                               max_transaction_retry_time=1)
    sync.neo4j_driver = lambda: zly
    pokaz(sync.przetworz_partie())
    print("Zdarzenia z błędem (v_outbox_problemy):")
    pokaz(pg_query("SELECT outbox_id, typ_zdarzenia, proby, left(ostatni_blad, 80) AS blad, nastepna_proba "
                   "FROM v_outbox_problemy"))
    print("SQL ma wypożyczenie, a Neo4j jeszcze nie – bazy są chwilowo niespójne.")

    # 6 -------------------------------------------------------------------------
    krok("6. Neo4j wraca -> ponowienie przetwarza zaległe zdarzenia (idempotentnie)")
    sync.neo4j_driver = prawdziwy
    zly.close()
    with pg_connect() as conn:   # na potrzeby demo nie czekamy na odstęp ponowienia
        conn.execute("UPDATE outbox SET nastepna_proba = now() WHERE przetworzono IS NULL")
    pokaz(sync.przetworz_partie())
    pokaz(sync.stan_kolejki())
    rez_ids = [p["rezerwacja_id"] for p in wynik["pozycje"]]
    print("Neo4j – relacje WYPOZYCZYL dla nowych rezerwacji:")
    pokaz(neo4j_query("MATCH (c:Czytelnik)-[w:WYPOZYCZYL]->(p:Publikacja) WHERE w.rezerwacja_id IN $ids "
                      "RETURN c.czytelnik_id AS czytelnik, p.tytul AS tytul, w.rezerwacja_id AS rezerwacja", ids=rez_ids))
    print("MongoDB – zdarzenia z synchronizacji:")
    pokaz(list(mongo_db().zdarzenia.find({"dane.rezerwacja_id": {"$in": rez_ids}, "zrodlo": "sync"},
                                         {"_id": 0, "typ": 1, "outbox_id": 1, "publikacja_id": 1})))
    print("Ponowne przetworzenie tych samych zdarzeń nie tworzy duplikatów (MERGE / upsert po outbox_id).")

    # 7 -------------------------------------------------------------------------
    krok("7. Zwrot po terminie (symulacja: data zwrotu = termin + 9 dni) i kara")
    with pg_connect() as conn:
        kara = conn.execute("SELECT fn_zwroc(%s, NULL, false, 'blik', CURRENT_DATE + 23) AS k", (rez_ids[0],)).fetchone()
    print("Kara:", kara["k"], "zł")
    pokaz(pg_query("SELECT k.powod, k.kwota, p.metoda FROM kary k LEFT JOIN platnosci p ON p.kara_id = k.kara_id "
                   "WHERE k.rezerwacja_id = %s", (rez_ids[0],)))
    sync.przetworz_partie()

    # 8 -------------------------------------------------------------------------
    krok("8. Funkcje przekrojowe (3 bazy razem)")
    pub = pg_query("SELECT publikacja_id FROM egzemplarze WHERE egzemplarz_id = %s", (egz[1],))[0]["publikacja_id"]
    s = uslugi.strona_publikacji(pub, date.today(), date.today() + timedelta(days=14), czytelnik)
    print(f"Strona publikacji {pub}: «{s['publikacja']['tytul']}»")
    pokaz({"dostepnosc_SQL": s["sql"]["dostepnosc"], "ocena_Mongo": s["recenzje"]["statystyki"],
           "powiazane_Neo4j": s["neo4j"]["powiazane_lektury"][:3], "czytali_tez_Neo4j": s["neo4j"]["czytali_tez"][:3]})
    try:
        n = uslugi.najblizszy_dostepny(pub, czytelnik, date.today() + timedelta(days=1), date.today() + timedelta(days=10))
        print("Najbliższa filia z wolnym egzemplarzem:")
        pokaz(n["najblizsza_dostepna"])
    except uslugi.BladBiznesowy as ex:
        print("Najbliższa filia:", ex)
    p = uslugi.profil_czytelnika(czytelnik)
    print("Profil – rekomendacje z Neo4j:")
    pokaz(p["neo4j"]["rekomendacje"][:5])
    print("\nKoniec demonstracji.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
