"""BiblioHub – API (FastAPI). Dokumentacja interaktywna: http://localhost:8000/docs

Uruchomienie:  uvicorn app.main:app --reload
"""
import time
from datetime import date, timedelta
from typing import Literal

from bson import ObjectId
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import mongo_zapytania as mq
from app import uslugi
from app.db import mongo_db, neo4j_query, pg_query
from app.sync import przetworz_partie, stan_kolejki
from app.zapytania import cypher, sql_raporty

app = FastAPI(
    title="BiblioHub – biblioteka akademicka na trzech bazach",
    description="PostgreSQL (transakcje) + MongoDB (katalog, recenzje, zdarzenia) + Neo4j (rekomendacje, powiązania)",
    version="1.0",
)


@app.middleware("http")
async def _pomiar_czasu(request: Request, call_next):
    """Wypisuje w konsoli czas obsługi każdego zapytania i dodaje nagłówek X-Czas-ms."""
    start = time.perf_counter()
    odpowiedz = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    odpowiedz.headers["X-Czas-ms"] = f"{ms:.0f}"
    if not request.url.path.startswith(("/docs", "/openapi", "/favicon")):
        print(f"{request.method} {request.url.path} -> {odpowiedz.status_code} w {ms:.0f} ms")
    return odpowiedz


@app.exception_handler(uslugi.BladBiznesowy)
async def _blad_biznesowy(_: Request, ex: uslugi.BladBiznesowy):
    return JSONResponse(status_code=ex.kod, content={"blad": str(ex)})


def _json(obj):
    """ObjectId/Decimal/daty -> typy JSON."""
    return jsonable_encoder(obj, custom_encoder={ObjectId: str})


# ------------------------------------------------------------ funkcje przekrojowe
@app.get("/publikacje/{publikacja_id}", tags=["Funkcje przekrojowe"],
         summary="Strona publikacji: MongoDB (opis, recenzje) + SQL (dostępność) + Neo4j (powiązane, czytali też)")
def strona_publikacji(publikacja_id: int, od: date | None = None, do: date | None = None,
                      czytelnik_id: int | None = None):
    return _json(uslugi.strona_publikacji(publikacja_id, od, do, czytelnik_id))


@app.get("/publikacje/{publikacja_id}/najblizsza-filia", tags=["Funkcje przekrojowe"],
         summary="Najbliższy dostępny egzemplarz: Neo4j (odległości) + SQL (wolne egzemplarze w terminie)")
def najblizsza_filia(publikacja_id: int, czytelnik_id: int, od: date | None = None, do: date | None = None):
    od = od or date.today()
    do = do or od + timedelta(days=14)
    return _json(uslugi.najblizszy_dostepny(publikacja_id, czytelnik_id, od, do))


@app.get("/czytelnicy/{czytelnik_id}/profil", tags=["Funkcje przekrojowe"],
         summary="Profil czytelnika: SQL (historia, saldo) + MongoDB (ostatnio oglądane) + Neo4j (rekomendacje)")
def profil(czytelnik_id: int):
    return _json(uslugi.profil_czytelnika(czytelnik_id))


# ------------------------------------------------------------ operacje
class RezerwacjaWe(BaseModel):
    czytelnik_id: int
    publikacja_id: int
    od: date
    do: date
    filia_id: int | None = None


class WypozyczenieWe(BaseModel):
    czytelnik_id: int
    filia_id: int
    egzemplarze: list[int] = Field(min_length=1)
    dni: int | None = None
    metoda: Literal["gotowka", "karta", "blik", "przelew"] = "karta"


class ZwrotWe(BaseModel):
    stan: Literal["nowy", "dobry", "zuzyty", "uszkodzony"] | None = None
    zagubiony: bool = False
    metoda: Literal["gotowka", "karta", "blik", "przelew"] | None = None


class RecenzjaWe(BaseModel):
    czytelnik_id: int
    publikacja_id: int
    ocena: int = Field(ge=1, le=5)
    tresc: str = ""


@app.post("/rezerwacje", tags=["Operacje"], status_code=201,
          summary="Rezerwacja dowolnego wolnego egzemplarza (fn_zarezerwuj, EXCLUDE pilnuje kolizji)")
def rezerwuj(dane: RezerwacjaWe):
    return _json(uslugi.zarezerwuj(dane.czytelnik_id, dane.publikacja_id, dane.od, dane.do, dane.filia_id))


@app.delete("/rezerwacje/{rezerwacja_id}", tags=["Operacje"], summary="Anulowanie rezerwacji")
def anuluj(rezerwacja_id: int):
    return uslugi.anuluj_rezerwacje(rezerwacja_id)


@app.post("/wypozyczenia", tags=["Operacje"], status_code=201,
          summary="Wypożyczenie kilku egzemplarzy w jednej transakcji (fn_wypozycz)")
def wypozycz(dane: WypozyczenieWe):
    return _json(uslugi.wypozycz(dane.czytelnik_id, dane.filia_id, dane.egzemplarze, dane.dni, dane.metoda))


@app.post("/zwroty/{rezerwacja_id}", tags=["Operacje"], summary="Zwrot z naliczeniem kar (fn_zwroc)")
def zwroc(rezerwacja_id: int, dane: ZwrotWe | None = None):
    dane = dane or ZwrotWe()
    return _json(uslugi.zwroc(rezerwacja_id, dane.stan, dane.zagubiony, dane.metoda))


@app.post("/recenzje", tags=["Operacje"], status_code=201, summary="Dodanie/aktualizacja recenzji (MongoDB + Neo4j)")
def recenzja(dane: RecenzjaWe):
    return uslugi.dodaj_recenzje(dane.czytelnik_id, dane.publikacja_id, dane.ocena, dane.tresc)


# ------------------------------------------------------------ katalog
@app.get("/katalog/szukaj", tags=["Katalog (MongoDB)"],
         summary="Wyszukiwarka z filtrami zależnymi od typu, np. typ=ksiazka&oprawa=twarda&min_stron=300")
def szukaj(request: Request, q: str | None = None,
           typ: Literal["ksiazka", "artykul", "ebook", "czasopismo"] | None = None,
           czytelnik_id: int | None = None, limit: int = Query(20, le=100)):
    zarezerwowane = {"q", "typ", "czytelnik_id", "limit"}
    filtry = {k: v for k, v in request.query_params.items() if k not in zarezerwowane}
    return _json(uslugi.szukaj_w_katalogu(q, typ, czytelnik_id, limit, **filtry))


@app.get("/katalog/filtry", tags=["Katalog (MongoDB)"], summary="Dostępne filtry dla każdego typu publikacji")
def filtry():
    return {"wspolne": list(mq.FILTRY_WSPOLNE),
            **{typ: list(f) for typ, f in mq.FILTRY_TYPU.items()}}


@app.post("/rekomendacje/koszyk", tags=["Rekomendacje (Neo4j)"],
          summary="Lektury powiązane z koszykiem (cytowania do 2 kroków)")
def rekomendacje_koszyk(koszyk: list[int], czytelnik_id: int | None = None, limit: int = 10):
    return neo4j_query(cypher()["powiazane_z_koszykiem"]["zapytanie"],
                       koszyk=koszyk, czytelnik_id=czytelnik_id, limit=limit)


# ------------------------------------------------------------ raporty
@app.get("/raporty", tags=["Raporty"], summary="Lista raportów we wszystkich bazach")
def lista_raportow():
    return {
        "sql": {k: v["opis"] for k, v in sql_raporty().items()},
        "mongo": {k: v[0] for k, v in mq.AGREGACJE.items()},
        "neo4j": {k: v["opis"] for k, v in cypher().items()},
    }


@app.get("/raporty/sql/{nazwa}", tags=["Raporty"])
def raport_sql(nazwa: str):
    if nazwa not in sql_raporty():
        raise HTTPException(404, f"Nieznany raport. Dostępne: {list(sql_raporty())}")
    return _json(pg_query(sql_raporty()[nazwa]["zapytanie"]))


@app.get("/raporty/mongo/{nazwa}", tags=["Raporty"])
def raport_mongo(nazwa: str):
    if nazwa not in mq.AGREGACJE:
        raise HTTPException(404, f"Nieznana agregacja. Dostępne: {list(mq.AGREGACJE)}")
    return _json(mq.AGREGACJE[nazwa][1]())


@app.get("/raporty/neo4j/{nazwa}", tags=["Raporty"],
         summary="Zapytanie Cypher; parametry jako query string, np. ?czytelnik_id=5&limit=10")
def raport_neo4j(nazwa: str, request: Request):
    if nazwa not in cypher():
        raise HTTPException(404, f"Nieznane zapytanie. Dostępne: {list(cypher())}")
    params: dict = {"czytelnik_id": None, "publikacja_id": None, "koszyk": [], "limit": 10}
    for k, v in request.query_params.items():
        if k == "koszyk":
            params[k] = [int(x) for x in v.split(",") if x]
        else:
            params[k] = int(v) if v.lstrip("-").isdigit() else v
    return _json(neo4j_query(cypher()[nazwa]["zapytanie"], **params))


# ------------------------------------------------------------ diagnostyka
@app.get("/diagnostyka", tags=["Synchronizacja"],
         summary="Czy bazy odpowiadają i jak szybko (pomocne, gdy coś długo się ładuje)")
def diagnostyka():
    def zmierz(nazwa, funkcja):
        start = time.perf_counter()
        try:
            funkcja()
            return {"baza": nazwa, "ok": True, "ms": round((time.perf_counter() - start) * 1000)}
        except Exception as ex:  # noqa: BLE001
            return {"baza": nazwa, "ok": False, "ms": round((time.perf_counter() - start) * 1000),
                    "blad": f"{type(ex).__name__}: {ex}"[:300]}
    return [zmierz("PostgreSQL", lambda: pg_query("SELECT 1")),
            zmierz("MongoDB", lambda: mongo_db().command("ping")),
            zmierz("Neo4j", lambda: neo4j_query("RETURN 1 AS ok"))]


# ------------------------------------------------------------ synchronizacja
@app.get("/sync/stan", tags=["Synchronizacja"], summary="Stan kolejki outbox i zdarzenia z błędami")
def sync_stan():
    return _json({"kolejka": stan_kolejki(), "problemy": pg_query("SELECT * FROM v_outbox_problemy LIMIT 20")})


@app.post("/sync/uruchom", tags=["Synchronizacja"], summary="Przetwórz zaległe zdarzenia outbox teraz")
def sync_uruchom():
    return przetworz_partie()
