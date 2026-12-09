"""MongoDB – potoki agregacji i wyszukiwarka katalogu."""
from datetime import datetime, timedelta, timezone

from app.db import mongo_db


def _od(dni: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=dni)


# --------------------------------------------------------------------------
# A1. Średnia ocena i liczba recenzji na publikację  ($group, $lookup, $unwind)
# --------------------------------------------------------------------------
def potok_oceny_publikacji(min_recenzji: int = 3, limit: int = 15) -> list:
    return [
        {"$group": {"_id": "$publikacja_id",
                    "srednia": {"$avg": "$ocena"},
                    "liczba": {"$sum": 1},
                    "oceny": {"$push": "$ocena"}}},
        {"$match": {"liczba": {"$gte": min_recenzji}}},
        {"$lookup": {"from": "publikacje", "localField": "_id", "foreignField": "sql_id",
                     "pipeline": [{"$project": {"_id": 0, "tytul": 1, "typ": 1}}],
                     "as": "pub"}},
        {"$unwind": "$pub"},
        {"$project": {"_id": 0, "publikacja_id": "$_id", "tytul": "$pub.tytul", "typ": "$pub.typ",
                      "srednia": {"$round": ["$srednia", 2]}, "liczba": 1,
                      "piatek": {"$size": {"$filter": {"input": "$oceny", "cond": {"$eq": ["$$this", 5]}}}},
                      "jedynek": {"$size": {"$filter": {"input": "$oceny", "cond": {"$eq": ["$$this", 1]}}}}}},
        {"$sort": {"srednia": -1, "liczba": -1}},
        {"$limit": limit},
    ]


def oceny_publikacji(min_recenzji: int = 5, limit: int = 15) -> list[dict]:
    return list(mongo_db().recenzje.aggregate(potok_oceny_publikacji(min_recenzji, limit)))


def potok_odswiez_statystyki() -> list:
    """Wzorzec 'computed': podsumowanie recenzji zapisywane w dokumencie publikacji ($merge)."""
    return [
        {"$group": {"_id": "$publikacja_id", "srednia": {"$avg": "$ocena"}, "liczba": {"$sum": 1}}},
        {"$project": {"_id": 0, "sql_id": "$_id",
                      "statystyki": {"liczba_recenzji": "$liczba",
                                     "srednia_ocena": {"$round": ["$srednia", 2]}}}},
        {"$merge": {"into": "publikacje", "on": "sql_id",
                    "whenMatched": [{"$set": {"statystyki": "$$new.statystyki"}}],
                    "whenNotMatched": "discard"}},
    ]


def odswiez_statystyki() -> None:
    list(mongo_db().recenzje.aggregate(potok_odswiez_statystyki()))


# --------------------------------------------------------------------------
# A2. Lejek "wyświetlenie -> koszyk -> wypożyczenie" dla kategorii (typu)
# --------------------------------------------------------------------------
def potok_lejek(dni: int = 30) -> list:
    return [
        {"$match": {"typ": {"$in": ["wyswietlenie", "dodanie_do_koszyka", "wypozyczenie"]},
                    "ts": {"$gte": _od(dni)},
                    "publikacja_id": {"$ne": None}}},
        # najpierw grupujemy po publikacji -> mniej operacji $lookup
        {"$group": {"_id": {"pub": "$publikacja_id", "krok": "$typ"},
                    "zdarzen": {"$sum": 1},
                    "czytelnicy": {"$addToSet": "$czytelnik_id"}}},
        {"$lookup": {"from": "publikacje", "localField": "_id.pub", "foreignField": "sql_id",
                     "pipeline": [{"$project": {"_id": 0, "typ": 1}}], "as": "pub"}},
        {"$unwind": "$pub"},
        {"$group": {"_id": {"kategoria": "$pub.typ", "krok": "$_id.krok"},
                    "zdarzen": {"$sum": "$zdarzen"},
                    "czytelnicy": {"$push": "$czytelnicy"}}},
        {"$project": {"zdarzen": 1,
                      "unikalni": {"$size": {"$reduce": {"input": "$czytelnicy", "initialValue": [],
                                                         "in": {"$setUnion": ["$$value", "$$this"]}}}}}},
        {"$group": {"_id": "$_id.kategoria",
                    "kroki": {"$push": {"k": "$_id.krok", "v": "$unikalni"}}}},
        {"$project": {"_id": 0, "kategoria": "$_id", "kroki": {"$arrayToObject": "$kroki"}}},
        {"$project": {"kategoria": 1,
                      "wyswietlili": {"$ifNull": ["$kroki.wyswietlenie", 0]},
                      "dodali_do_koszyka": {"$ifNull": ["$kroki.dodanie_do_koszyka", 0]},
                      "wypozyczyli": {"$ifNull": ["$kroki.wypozyczenie", 0]}}},
        {"$addFields": {
            "konwersja_koszyk_proc": {"$cond": [{"$gt": ["$wyswietlili", 0]},
                                                {"$round": [{"$multiply": [{"$divide": ["$dodali_do_koszyka", "$wyswietlili"]}, 100]}, 1]},
                                                None]},
            "konwersja_wypozyczenie_proc": {"$cond": [{"$gt": ["$dodali_do_koszyka", 0]},
                                                      {"$round": [{"$multiply": [{"$divide": ["$wypozyczyli", "$dodali_do_koszyka"]}, 100]}, 1]},
                                                      None]}}},
        {"$sort": {"kategoria": 1}},
    ]


def lejek(dni: int = 30) -> list[dict]:
    return list(mongo_db().zdarzenia.aggregate(potok_lejek(dni)))


# --------------------------------------------------------------------------
# A3. Najpopularniejsze wyszukiwane frazy w każdym tygodniu
# --------------------------------------------------------------------------
def potok_top_frazy(tygodnie: int = 4, top: int = 5) -> list:
    return [
        {"$match": {"typ": "wyszukiwanie", "ts": {"$gte": _od(7 * tygodnie)}}},
        {"$group": {"_id": {"rok": {"$isoWeekYear": "$ts"}, "tydzien": {"$isoWeek": "$ts"},
                            "fraza": {"$toLower": "$fraza"}},
                    "liczba": {"$sum": 1}}},
        {"$sort": {"_id.rok": 1, "_id.tydzien": 1, "liczba": -1, "_id.fraza": 1}},
        {"$group": {"_id": {"rok": "$_id.rok", "tydzien": "$_id.tydzien"},
                    "wyszukiwan": {"$sum": "$liczba"},
                    "frazy": {"$push": {"fraza": "$_id.fraza", "liczba": "$liczba"}}}},
        {"$sort": {"_id.rok": 1, "_id.tydzien": 1}},
        {"$project": {"_id": 0,
                      "tydzien": {"$concat": [{"$toString": "$_id.rok"}, "-W",
                                              {"$toString": "$_id.tydzien"}]},
                      "wyszukiwan": 1,
                      "top": {"$slice": ["$frazy", top]}}},
    ]


def top_frazy(tygodnie: int = 4, top: int = 5) -> list[dict]:
    return list(mongo_db().zdarzenia.aggregate(potok_top_frazy(tygodnie, top)))


# --------------------------------------------------------------------------
# A4. Przekrój katalogu – $facet + $bucket + $unwind w jednym przebiegu
# --------------------------------------------------------------------------
def potok_przekroj_katalogu() -> list:
    return [
        {"$facet": {
            "wg_typu": [
                {"$group": {"_id": "$typ", "liczba": {"$sum": 1}}},
                {"$sort": {"liczba": -1}}],
            "wg_okresu_wydania": [
                {"$bucket": {"groupBy": "$rok_wydania",
                             "boundaries": [1450, 1990, 2000, 2010, 2015, 2020, 2101],
                             "default": "brak",
                             "output": {"liczba": {"$sum": 1},
                                        "sredni_rok": {"$avg": "$rok_wydania"}}}},
                {"$project": {"liczba": 1, "sredni_rok": {"$round": ["$sredni_rok", 0]}}}],
            "wg_sredniej_oceny": [
                {"$match": {"statystyki.liczba_recenzji": {"$gt": 0}}},
                {"$bucket": {"groupBy": "$statystyki.srednia_ocena",
                             "boundaries": [0, 2, 3, 3.5, 4, 4.5, 5.01],
                             "output": {"liczba": {"$sum": 1}}}}],
            "top_slowa_kluczowe": [
                {"$unwind": "$slowa_kluczowe"},
                {"$group": {"_id": "$slowa_kluczowe", "liczba": {"$sum": 1}}},
                {"$sort": {"liczba": -1, "_id": 1}},
                {"$limit": 10}],
            "wg_jezyka": [
                {"$group": {"_id": "$jezyk", "liczba": {"$sum": 1}}},
                {"$sort": {"liczba": -1}}],
        }}
    ]


def przekroj_katalogu() -> dict:
    return list(mongo_db().publikacje.aggregate(potok_przekroj_katalogu()))[0]


# --------------------------------------------------------------------------
# A5. Ranking autorów ($unwind po tablicy zagnieżdżonych autorów)
# --------------------------------------------------------------------------
def potok_ranking_autorow(limit: int = 10) -> list:
    return [
        {"$unwind": "$autorzy"},
        {"$group": {"_id": "$autorzy.autor_id",
                    "autor": {"$first": {"$concat": ["$autorzy.imie", " ", "$autorzy.nazwisko"]}},
                    "publikacji": {"$sum": 1},
                    "typy": {"$addToSet": "$typ"},
                    "dziedziny": {"$addToSet": {"$arrayElemAt": ["$dziedziny", 0]}},
                    "srednia_ocen": {"$avg": "$statystyki.srednia_ocena"}}},
        {"$sort": {"publikacji": -1, "srednia_ocen": -1}},
        {"$limit": limit},
        {"$project": {"_id": 0, "autor_id": "$_id", "autor": 1, "publikacji": 1, "typy": 1,
                      "dziedziny": 1, "srednia_ocen": {"$round": ["$srednia_ocen", 2]}}},
    ]


def ranking_autorow(limit: int = 10) -> list[dict]:
    return list(mongo_db().publikacje.aggregate(potok_ranking_autorow(limit)))


# --------------------------------------------------------------------------
# A6. Ostatnio oglądane publikacje czytelnika (profil)
# --------------------------------------------------------------------------
def potok_ostatnio_ogladane(czytelnik_id: int, limit: int = 10) -> list:
    return [
        {"$match": {"czytelnik_id": czytelnik_id, "typ": "wyswietlenie"}},
        {"$sort": {"ts": -1}},
        {"$group": {"_id": "$publikacja_id", "ostatnio": {"$first": "$ts"}, "razy": {"$sum": 1}}},
        {"$sort": {"ostatnio": -1}},
        {"$limit": limit},
        {"$lookup": {"from": "publikacje", "localField": "_id", "foreignField": "sql_id",
                     "pipeline": [{"$project": {"_id": 0, "tytul": 1, "typ": 1}}], "as": "pub"}},
        {"$unwind": {"path": "$pub", "preserveNullAndEmptyArrays": True}},
        {"$project": {"_id": 0, "publikacja_id": "$_id", "tytul": "$pub.tytul", "typ": "$pub.typ",
                      "ostatnio": 1, "razy": 1}},
    ]


def ostatnio_ogladane(czytelnik_id: int, limit: int = 10) -> list[dict]:
    return list(mongo_db().zdarzenia.aggregate(potok_ostatnio_ogladane(czytelnik_id, limit)))


# --------------------------------------------------------------------------
# Wyszukiwarka katalogu z filtrami zależnymi od typu publikacji
# --------------------------------------------------------------------------
# nazwa filtra -> (pole w dokumencie, operator)
FILTRY_WSPOLNE = {
    "dziedzina": ("dziedziny", "eq"),
    "jezyk": ("jezyk", "eq"),
    "rok_od": ("rok_wydania", "gte"),
    "rok_do": ("rok_wydania", "lte"),
}
FILTRY_TYPU = {
    "ksiazka": {
        "oprawa": ("parametry.oprawa", "eq"),
        "wydawnictwo": ("parametry.wydawnictwo", "eq"),
        "min_stron": ("parametry.liczba_stron", "gte"),
        "max_stron": ("parametry.liczba_stron", "lte"),
        "min_wydanie": ("parametry.wydanie", "gte"),
    },
    "artykul": {
        "recenzowany": ("parametry.recenzowany", "bool"),
        "open_access": ("parametry.open_access", "bool"),
        "czasopismo": ("parametry.czasopismo.tytul", "eq"),
        "min_punkty": ("parametry.czasopismo.punkty", "gte"),
    },
    "ebook": {
        "format": ("parametry.formaty", "format"),
        "drm": ("parametry.drm", "bool"),
        "licencja": ("parametry.licencja.typ", "eq"),
        "max_rozmiar_mb": ("parametry.formaty", "rozmiar"),
    },
    "czasopismo": {
        "czestotliwosc": ("parametry.czestotliwosc", "eq"),
        "min_punkty": ("parametry.punkty_ministerialne", "gte"),
    },
}


def _bool(v) -> bool:
    return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "tak", "t", "yes")


def _liczba(v):
    return v if isinstance(v, (int, float)) else (float(v) if "." in str(v) else int(v))


def zbuduj_filtr(q: str | None = None, typ: str | None = None, **filtry) -> dict:
    """Buduje zapytanie find() – np. typ='ksiazka', oprawa='twarda', min_stron=300."""
    zapytanie: dict = {}
    if q:
        zapytanie["$text"] = {"$search": q}
    if typ:
        zapytanie["typ"] = typ
    dozwolone = dict(FILTRY_WSPOLNE)
    if typ:
        dozwolone.update(FILTRY_TYPU.get(typ, {}))
    for nazwa, wartosc in filtry.items():
        if wartosc is None:
            continue
        if nazwa not in dozwolone:
            raise ValueError(f"Nieznany filtr '{nazwa}' dla typu '{typ}'. Dozwolone: {sorted(dozwolone)}")
        pole, op = dozwolone[nazwa]
        if op == "eq":
            zapytanie[pole] = wartosc
        elif op in ("gte", "lte"):
            zapytanie.setdefault(pole, {})[f"${op}"] = _liczba(wartosc)
        elif op == "bool":
            zapytanie[pole] = _bool(wartosc)
        elif op == "format":       # tablica obiektów -> $elemMatch
            zapytanie.setdefault(pole, {}).setdefault("$elemMatch", {})["format"] = str(wartosc).upper()
        elif op == "rozmiar":
            zapytanie.setdefault(pole, {}).setdefault("$elemMatch", {})["rozmiar_mb"] = {"$lte": _liczba(wartosc)}
    return zapytanie


def szukaj(q: str | None = None, typ: str | None = None, limit: int = 20, **filtry) -> list[dict]:
    zapytanie = zbuduj_filtr(q, typ, **filtry)
    projekcja = {"_id": 0, "sql_id": 1, "typ": 1, "tytul": 1, "rok_wydania": 1,
                 "autorzy.nazwisko": 1, "dziedziny": 1, "parametry": 1, "statystyki": 1}
    if q:
        projekcja["score"] = {"$meta": "textScore"}
        kursor = mongo_db().publikacje.find(zapytanie, projekcja).sort([("score", {"$meta": "textScore"})])
    else:
        kursor = mongo_db().publikacje.find(zapytanie, projekcja).sort([("rok_wydania", -1), ("sql_id", 1)])
    return list(kursor.limit(limit))


# Rejestr agregacji do raportów i API
AGREGACJE = {
    "oceny_publikacji": ("Średnia ocena i liczba recenzji na publikację ($group, $lookup, $unwind)", oceny_publikacji),
    "lejek": ("Lejek wyświetlenie → koszyk → wypożyczenie wg kategorii, 30 dni ($group, $lookup, $reduce)", lejek),
    "top_frazy": ("Najpopularniejsze wyszukiwane frazy w tygodniach ($group, $isoWeek, $slice)", top_frazy),
    "przekroj_katalogu": ("Przekrój katalogu ($facet, $bucket, $unwind)", przekroj_katalogu),
    "ranking_autorow": ("Ranking autorów ($unwind po zagnieżdżonej tablicy autorów)", ranking_autorow),
}
