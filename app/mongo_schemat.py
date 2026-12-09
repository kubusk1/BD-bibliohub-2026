"""MongoDB – kolekcje, walidacja $jsonSchema i indeksy."""
from pymongo import ASCENDING, DESCENDING, TEXT
from pymongo.errors import CollectionInvalid

TYPY_PUBLIKACJI = ["ksiazka", "artykul", "ebook", "czasopismo"]
TYPY_ZDARZEN = ["wyswietlenie", "wyszukiwanie", "dodanie_do_koszyka",
                "rezerwacja", "wypozyczenie", "zwrot", "anulowanie"]
TTL_ZDARZEN_S = 90 * 24 * 3600          # zdarzenia starsze niż 90 dni są usuwane

# ------------------------------------------------------------------ publikacje
# Walidowane są pola WSPÓLNE wszystkim typom. Dodatkowo (anyOf) dla każdego
# typu wymagamy jego kluczowych parametrów – reszta parametrów jest dowolna.
WALIDATOR_PUBLIKACJE = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["sql_id", "typ", "tytul", "rok_wydania", "jezyk",
                     "autorzy", "dziedziny", "parametry"],
        "properties": {
            "sql_id": {"bsonType": "int", "minimum": 1,
                       "description": "publikacja_id z bazy SQL"},
            "typ": {"enum": TYPY_PUBLIKACJI},
            "tytul": {"bsonType": "string", "minLength": 1, "maxLength": 300},
            "rok_wydania": {"bsonType": "int", "minimum": 1450, "maximum": 2100},
            "jezyk": {"bsonType": "string", "pattern": "^[a-z]{2}$"},
            "autorzy": {
                "bsonType": "array", "minItems": 1,
                "items": {
                    "bsonType": "object",
                    "required": ["autor_id", "imie", "nazwisko"],
                    "properties": {
                        "autor_id": {"bsonType": "int"},
                        "imie": {"bsonType": "string"},
                        "nazwisko": {"bsonType": "string"},
                        "rola": {"enum": ["autor", "redaktor", "tlumacz"]},
                    },
                },
            },
            "dziedziny": {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string"}},
            "slowa_kluczowe": {"bsonType": "array", "items": {"bsonType": "string"}},
            "opis": {"bsonType": "string"},
            "parametry": {"bsonType": "object"},
            "statystyki": {
                "bsonType": "object",
                "properties": {
                    "liczba_recenzji": {"bsonType": "int", "minimum": 0},
                    "srednia_ocena": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 5},
                },
            },
        },
        "anyOf": [
            {"properties": {"typ": {"enum": ["ksiazka"]},
                            "parametry": {"required": ["isbn", "wydawnictwo", "liczba_stron", "oprawa"]}}},
            {"properties": {"typ": {"enum": ["artykul"]},
                            "parametry": {"required": ["doi", "czasopismo", "recenzowany"]}}},
            {"properties": {"typ": {"enum": ["ebook"]},
                            "parametry": {"required": ["isbn", "formaty", "drm"]}}},
            {"properties": {"typ": {"enum": ["czasopismo"]},
                            "parametry": {"required": ["issn", "czestotliwosc"]}}},
        ],
    }
}

WALIDATOR_RECENZJE = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["czytelnik_id", "publikacja_id", "ocena", "data"],
        "properties": {
            "czytelnik_id": {"bsonType": "int", "minimum": 1},
            "publikacja_id": {"bsonType": "int", "minimum": 1},
            "ocena": {"bsonType": "int", "minimum": 1, "maximum": 5},
            "tresc": {"bsonType": "string", "maxLength": 5000},
            "data": {"bsonType": "date"},
            "przydatna": {"bsonType": "int", "minimum": 0},
        },
    }
}

WALIDATOR_ZDARZENIA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["typ", "ts"],
        "properties": {
            "typ": {"enum": TYPY_ZDARZEN},
            "ts": {"bsonType": "date"},
            "czytelnik_id": {"bsonType": ["int", "null"]},
            "publikacja_id": {"bsonType": ["int", "null"]},
            "fraza": {"bsonType": "string"},
            "outbox_id": {"bsonType": "long"},
        },
    }
}

KOLEKCJE = {
    "publikacje": WALIDATOR_PUBLIKACJE,
    "recenzje": WALIDATOR_RECENZJE,
    "zdarzenia": WALIDATOR_ZDARZENIA,
}


def utworz_kolekcje(db, reset: bool = False) -> None:
    for nazwa, walidator in KOLEKCJE.items():
        if reset:
            db.drop_collection(nazwa)
        try:
            db.create_collection(nazwa, validator=walidator,
                                 validationLevel="strict", validationAction="error")
        except CollectionInvalid:
            # kolekcja istnieje – aktualizujemy walidator
            db.command("collMod", nazwa, validator=walidator,
                       validationLevel="strict", validationAction="error")
    utworz_indeksy(db)


def utworz_indeksy(db) -> None:
    pub = db.publikacje
    pub.create_index([("sql_id", ASCENDING)], unique=True, name="ux_sql_id")
    # złożony: filtrowanie katalogu po typie i dziedzinie, sortowanie po roku
    pub.create_index([("typ", ASCENDING), ("dziedziny", ASCENDING), ("rok_wydania", DESCENDING)],
                     name="ix_typ_dziedzina_rok")
    # tekstowy: wyszukiwarka katalogu (język 'none' – MongoDB nie ma stemmera polskiego)
    pub.create_index([("tytul", TEXT), ("slowa_kluczowe", TEXT), ("autorzy.nazwisko", TEXT), ("opis", TEXT)],
                     name="tx_katalog", default_language="none",
                     weights={"tytul": 10, "slowa_kluczowe": 5, "autorzy.nazwisko": 5, "opis": 1})
    pub.create_index([("autorzy.autor_id", ASCENDING)], name="ix_autor")

    rec = db.recenzje
    rec.create_index([("publikacja_id", ASCENDING), ("data", DESCENDING)], name="ix_publikacja_data")
    rec.create_index([("czytelnik_id", ASCENDING), ("publikacja_id", ASCENDING)],
                     unique=True, name="ux_czytelnik_publikacja")

    zd = db.zdarzenia
    zd.create_index([("ts", ASCENDING)], expireAfterSeconds=TTL_ZDARZEN_S, name="ttl_90_dni")
    zd.create_index([("czytelnik_id", ASCENDING), ("typ", ASCENDING), ("ts", DESCENDING)],
                    name="ix_czytelnik_typ_ts")
    zd.create_index([("typ", ASCENDING), ("ts", DESCENDING)], name="ix_typ_ts")
    # idempotencja synchronizacji: jedno zdarzenie outbox = jeden dokument
    zd.create_index([("outbox_id", ASCENDING)], unique=True, name="ux_outbox_id",
                    partialFilterExpression={"outbox_id": {"$exists": True}})
