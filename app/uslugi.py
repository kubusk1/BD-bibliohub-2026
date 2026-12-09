"""Logika aplikacji: funkcje przekrojowe (kilka baz) i operacje zapisu."""
from datetime import date, datetime, timedelta, timezone

from app import mongo_zapytania as mq
from app.db import mongo_db, neo4j_query, pg_connect, pg_query
from app.zapytania import cypher_q


class BladBiznesowy(Exception):
    """Błąd zgłoszony przez bazę (reguła biznesowa) – zwracany jako HTTP 409/404."""

    def __init__(self, komunikat: str, kod: int = 409):
        super().__init__(komunikat)
        self.kod = kod


def _blad_pg(ex) -> BladBiznesowy:
    diag = getattr(ex, "diag", None)
    tekst = (diag.message_primary if diag and diag.message_primary else str(ex)).strip()
    sqlstate = getattr(ex, "sqlstate", None)
    if sqlstate == "23P01":
        tekst = "Kolizja terminów: egzemplarz jest już zarezerwowany/wypożyczony w tym okresie. " + tekst
    return BladBiznesowy(tekst, 404 if sqlstate in ("P0002",) else 409)


def _loguj_zdarzenie(typ: str, czytelnik_id: int | None, publikacja_id: int | None = None, **dane) -> None:
    """Zdarzenia analityczne (wyświetlenia, wyszukiwania) zapisujemy wprost do MongoDB –
    nie dotyczą pieniędzy ani dostępności, więc nie przechodzą przez SQL/outbox."""
    doc = {"typ": typ, "ts": datetime.now(timezone.utc), "czytelnik_id": czytelnik_id, "zrodlo": "api"}
    if publikacja_id is not None:
        doc["publikacja_id"] = publikacja_id
    doc.update(dane)
    mongo_db().zdarzenia.insert_one(doc)


# =============================================================================
# FUNKCJA PRZEKROJOWA 1: Strona publikacji (MongoDB + SQL + Neo4j)
# =============================================================================
def strona_publikacji(publikacja_id: int, od: date | None = None, do: date | None = None,
                      czytelnik_id: int | None = None) -> dict:
    od = od or date.today()
    do = do or od + timedelta(days=14)

    # --- MongoDB: opis, parametry zależne od typu, recenzje
    opis = mongo_db().publikacje.find_one({"sql_id": publikacja_id}, {"_id": 0})
    if not opis:
        raise BladBiznesowy(f"Publikacja {publikacja_id} nie istnieje w katalogu", 404)
    recenzje = list(mongo_db().recenzje.find({"publikacja_id": publikacja_id},
                                             {"_id": 0, "czytelnik_id": 1, "ocena": 1, "tresc": 1, "data": 1})
                    .sort("data", -1).limit(5))

    # --- SQL: wartość i dostępność egzemplarzy w filiach w podanym terminie
    with pg_connect() as conn:
        pub = conn.execute("SELECT publikacja_id, tytul, typ, wartosc FROM publikacje WHERE publikacja_id = %s",
                           (publikacja_id,)).fetchone()
        dostepnosc = conn.execute(
            """SELECT f.filia_id, f.nazwa AS filia, m.nazwa AS miasto,
                      count(e.egzemplarz_id) FILTER (WHERE e.status <> 'wycofany') AS egzemplarzy,
                      count(d.egzemplarz_id)                                        AS wolnych_w_terminie
               FROM egzemplarze e
               JOIN filie f  ON f.filia_id = e.filia_id
               JOIN miasta m ON m.miasto_id = f.miasto_id
               LEFT JOIN fn_dostepne_egzemplarze(%(pid)s, %(od)s, %(do)s) d ON d.egzemplarz_id = e.egzemplarz_id
               WHERE e.publikacja_id = %(pid)s
               GROUP BY f.filia_id, f.nazwa, m.nazwa
               ORDER BY wolnych_w_terminie DESC, f.filia_id""",
            {"pid": publikacja_id, "od": od, "do": do}).fetchall()

    # --- Neo4j: powiązane lektury (cytowania do 2 kroków) i "czytali też"
    powiazane = neo4j_query(cypher_q("powiazane_z_koszykiem"), koszyk=[publikacja_id],
                            czytelnik_id=czytelnik_id, limit=5)
    czytali_tez = neo4j_query(cypher_q("czytali_tez"), publikacja_id=publikacja_id,
                              czytelnik_id=czytelnik_id, limit=5)

    _loguj_zdarzenie("wyswietlenie", czytelnik_id, publikacja_id)
    return {
        "publikacja": opis,
        "sql": {"wartosc": pub["wartosc"] if pub else None,
                "termin": {"od": od, "do": do},
                "dostepnosc": dostepnosc,
                "fizyczne_egzemplarze": opis["typ"] in ("ksiazka", "czasopismo")},
        "recenzje": {"statystyki": opis.get("statystyki"), "ostatnie": recenzje},
        "neo4j": {"powiazane_lektury": powiazane, "czytali_tez": czytali_tez},
    }


# =============================================================================
# FUNKCJA PRZEKROJOWA 2: Najbliższy dostępny egzemplarz (Neo4j + SQL)
# =============================================================================
def najblizszy_dostepny(publikacja_id: int, czytelnik_id: int, od: date, do: date) -> dict:
    # Neo4j: filie posortowane wg odległości drogowej od miejsca zamieszkania
    filie = neo4j_query(cypher_q("filie_wg_odleglosci"), czytelnik_id=czytelnik_id)
    if not filie:
        raise BladBiznesowy(f"Czytelnik {czytelnik_id} nie ma miasta w grafie", 404)
    # SQL: wolne egzemplarze w terminie we wszystkich filiach (jedno zapytanie)
    wolne = pg_query("SELECT * FROM fn_dostepne_egzemplarze(%s, %s, %s, %s)",
                     (publikacja_id, od, do, [f["filia_id"] for f in filie]))
    wolne_wg_filii: dict[int, list] = {}
    for w in wolne:
        wolne_wg_filii.setdefault(w["filia_id"], []).append(w)
    ranking = [{**f, "wolnych": len(wolne_wg_filii.get(f["filia_id"], [])),
                "egzemplarze": [w["egzemplarz_id"] for w in wolne_wg_filii.get(f["filia_id"], [])]}
               for f in filie]
    najblizsza = next((r for r in ranking if r["wolnych"] > 0), None)
    return {"publikacja_id": publikacja_id, "czytelnik_id": czytelnik_id, "termin": {"od": od, "do": do},
            "skad": filie[0]["skad"], "najblizsza_dostepna": najblizsza,
            "wszystkie_filie": ranking}


# =============================================================================
# FUNKCJA PRZEKROJOWA 3: Profil czytelnika (SQL + MongoDB + Neo4j)
# =============================================================================
def profil_czytelnika(czytelnik_id: int) -> dict:
    with pg_connect() as conn:
        czytelnik = conn.execute(
            """SELECT c.czytelnik_id, c.numer_karty, c.imie, c.nazwisko, c.email, c.typ, c.aktywny,
                      c.data_rejestracji, m.nazwa AS miasto, t.max_dni, t.max_wypozyczen
               FROM czytelnicy c
               JOIN typy_czytelnikow t ON t.typ = c.typ
               LEFT JOIN adresy a ON a.czytelnik_id = c.czytelnik_id AND a.rodzaj = 'zamieszkania'
               LEFT JOIN miasta m ON m.miasto_id = a.miasto_id
               WHERE c.czytelnik_id = %s""", (czytelnik_id,)).fetchone()
        if not czytelnik:
            raise BladBiznesowy(f"Czytelnik {czytelnik_id} nie istnieje", 404)
        historia = conn.execute(
            """SELECT r.rezerwacja_id, p.publikacja_id, p.tytul, f.nazwa AS filia, r.status,
                      r.data_od, r.data_do, r.data_zwrotu,
                      CASE WHEN r.status = 'wypozyczona' AND r.data_do < CURRENT_DATE
                           THEN CURRENT_DATE - r.data_do END AS dni_po_terminie
               FROM rezerwacje r
               JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
               JOIN publikacje p  ON p.publikacja_id = e.publikacja_id
               JOIN filie f       ON f.filia_id = e.filia_id
               WHERE r.czytelnik_id = %s
               ORDER BY r.data_od DESC
               LIMIT 20""", (czytelnik_id,)).fetchall()
        saldo = conn.execute("SELECT suma_kar, suma_wplat, do_zaplaty FROM v_saldo_czytelnikow WHERE czytelnik_id = %s",
                             (czytelnik_id,)).fetchone()
        statystyki = conn.execute(
            """SELECT count(*) FILTER (WHERE status IN ('wypozyczona','zwrocona')) AS wypozyczen_lacznie,
                      count(*) FILTER (WHERE status = 'wypozyczona')                AS wypozyczonych_teraz,
                      count(*) FILTER (WHERE status = 'zarezerwowana')              AS rezerwacji
               FROM rezerwacje WHERE czytelnik_id = %s""", (czytelnik_id,)).fetchone()

    ostatnio = mq.ostatnio_ogladane(czytelnik_id, 10)
    recenzje = mongo_db().recenzje.count_documents({"czytelnik_id": czytelnik_id})

    rekomendacje = neo4j_query(cypher_q("rekomendacje_dla_czytelnika"), czytelnik_id=czytelnik_id, limit=8)
    if not rekomendacje:     # "zimny start" – brak historii
        rekomendacje = neo4j_query(cypher_q("popularne_w_dziedzinach"), czytelnik_id=czytelnik_id, limit=8)
    podobni = neo4j_query(cypher_q("podobni_czytelnicy"), czytelnik_id=czytelnik_id)

    return {
        "czytelnik": czytelnik,
        "sql": {"statystyki": statystyki, "saldo": saldo, "historia": historia},
        "mongo": {"ostatnio_ogladane": ostatnio, "liczba_recenzji": recenzje},
        "neo4j": {"rekomendacje": rekomendacje, "podobni_czytelnicy": podobni},
    }


# =============================================================================
# Operacje zapisu (SQL = źródło prawdy; MongoDB/Neo4j dostaną zmiany z outbox)
# =============================================================================
def zarezerwuj(czytelnik_id: int, publikacja_id: int, od: date, do: date, filia_id: int | None = None) -> dict:
    try:
        with pg_connect() as conn:
            rid = conn.execute("SELECT fn_zarezerwuj(%s, %s, %s, %s, %s) AS id",
                               (czytelnik_id, publikacja_id, od, do, filia_id)).fetchone()["id"]
            rez = conn.execute(
                """SELECT r.*, e.filia_id, e.numer_inwentarzowy FROM rezerwacje r
                   JOIN egzemplarze e USING (egzemplarz_id) WHERE r.rezerwacja_id = %s""", (rid,)).fetchone()
    except Exception as ex:
        if hasattr(ex, "sqlstate"):
            raise _blad_pg(ex) from ex
        raise
    return rez


def wypozycz(czytelnik_id: int, filia_id: int, egzemplarze: list[int], dni: int | None = None,
             metoda: str = "karta") -> dict:
    """Wywołuje fn_wypozycz – cała operacja w jednej transakcji SQL."""
    try:
        with pg_connect() as conn:          # wyjście z bloku = COMMIT, wyjątek = ROLLBACK
            wid = conn.execute("SELECT fn_wypozycz(%s, %s, %s, %s, %s) AS id",
                               (czytelnik_id, filia_id, egzemplarze, dni, metoda)).fetchone()["id"]
            pozycje = conn.execute(
                """SELECT pw.pozycja_id, r.rezerwacja_id, r.egzemplarz_id, p.tytul, r.data_od, r.data_do, pw.kaucja
                   FROM pozycje_wypozyczen pw
                   JOIN rezerwacje r  ON r.rezerwacja_id = pw.rezerwacja_id
                   JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
                   JOIN publikacje p  ON p.publikacja_id = e.publikacja_id
                   WHERE pw.wypozyczenie_id = %s ORDER BY pw.pozycja_id""", (wid,)).fetchall()
    except Exception as ex:
        if hasattr(ex, "sqlstate"):
            raise _blad_pg(ex) from ex
        raise
    return {"wypozyczenie_id": wid, "pozycje": pozycje}


def zwroc(rezerwacja_id: int, stan: str | None = None, zagubiony: bool = False, metoda: str | None = None) -> dict:
    try:
        with pg_connect() as conn:
            kara = conn.execute("SELECT fn_zwroc(%s, %s, %s, %s) AS kara",
                                (rezerwacja_id, stan, zagubiony, metoda)).fetchone()["kara"]
            kary = conn.execute("SELECT powod, kwota FROM kary WHERE rezerwacja_id = %s", (rezerwacja_id,)).fetchall()
    except Exception as ex:
        if hasattr(ex, "sqlstate"):
            raise _blad_pg(ex) from ex
        raise
    return {"rezerwacja_id": rezerwacja_id, "kara_razem": kara, "kary": kary}


def anuluj_rezerwacje(rezerwacja_id: int) -> dict:
    with pg_connect() as conn:
        wiersz = conn.execute(
            """UPDATE rezerwacje SET status = 'anulowana'
               WHERE rezerwacja_id = %s AND status = 'zarezerwowana' RETURNING rezerwacja_id""",
            (rezerwacja_id,)).fetchone()
    if not wiersz:
        raise BladBiznesowy("Można anulować tylko rezerwację w statusie 'zarezerwowana'", 409)
    return {"rezerwacja_id": rezerwacja_id, "status": "anulowana"}


def dodaj_recenzje(czytelnik_id: int, publikacja_id: int, ocena: int, tresc: str) -> dict:
    """Recenzje powstają w MongoDB (to ich główne miejsce). Relację OCENIL w Neo4j
    zapisujemy od razu; jeśli Neo4j zawiedzie – uzgodnij.py odtworzy ją z MongoDB."""
    if not pg_query("SELECT 1 FROM czytelnicy WHERE czytelnik_id = %s", (czytelnik_id,)):
        raise BladBiznesowy(f"Czytelnik {czytelnik_id} nie istnieje", 404)
    teraz = datetime.now(timezone.utc)
    mongo_db().recenzje.update_one(
        {"czytelnik_id": czytelnik_id, "publikacja_id": publikacja_id},
        {"$set": {"ocena": ocena, "tresc": tresc, "data": teraz}, "$setOnInsert": {"przydatna": 0}},
        upsert=True)
    mq.odswiez_statystyki()
    ostrzezenie = None
    try:
        neo4j_query("""MATCH (c:Czytelnik {czytelnik_id: $c}), (p:Publikacja {publikacja_id: $p})
                       MERGE (c)-[r:OCENIL]->(p) SET r.ocena = $o, r.data = date()""",
                    c=czytelnik_id, p=publikacja_id, o=ocena)
    except Exception as ex:  # noqa: BLE001
        ostrzezenie = f"Neo4j niedostępny ({type(ex).__name__}) – relacja zostanie odtworzona przez uzgodnij.py"
    return {"zapisano": True, "ostrzezenie": ostrzezenie}


def szukaj_w_katalogu(q: str | None, typ: str | None, czytelnik_id: int | None, limit: int, **filtry) -> list[dict]:
    try:
        wyniki = mq.szukaj(q, typ, limit, **filtry)
    except ValueError as ex:
        raise BladBiznesowy(str(ex), 400) from ex
    if q:
        _loguj_zdarzenie("wyszukiwanie", czytelnik_id, fraza=q, dane={"typ": typ, "filtry": filtry,
                                                                     "wynikow": len(wyniki)})
    return wyniki
