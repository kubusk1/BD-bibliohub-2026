"""Tworzy struktury we wszystkich trzech bazach.

    python -m scripts.setup_bazy           # tworzy brakujące obiekty
    python -m scripts.setup_bazy --reset   # usuwa wszystko i tworzy od nowa
"""
import argparse
import re
import sys

from app import config
from app.db import mongo_db, neo4j_driver, pg_connect
from app.mongo_schemat import utworz_kolekcje

PLIKI_SQL = ["01_schemat.sql", "02_funkcje_wyzwalacze.sql", "03_widoki.sql", "04_indeksy.sql"]


def setup_postgres(reset: bool) -> None:
    with pg_connect(autocommit=True) as conn:
        if reset:
            conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            conn.execute("CREATE SCHEMA public")
        else:
            istnieje = conn.execute("SELECT to_regclass('public.czytelnicy') IS NOT NULL AS jest").fetchone()["jest"]
            if istnieje:
                print("  PostgreSQL: schemat już istnieje (użyj --reset, aby utworzyć od nowa)")
                return
        for plik in PLIKI_SQL:
            sql = (config.ROOT / "sql" / plik).read_text(encoding="utf-8")
            conn.execute(sql)
            print(f"  PostgreSQL: wykonano {plik}")


def setup_mongo(reset: bool) -> None:
    utworz_kolekcje(mongo_db(), reset=reset)
    print("  MongoDB: kolekcje publikacje, recenzje, zdarzenia + walidacja + indeksy")


def polecenia_cypher(tekst: str) -> list[str]:
    bez_komentarzy = re.sub(r"//[^\n]*", "", tekst)
    return [p.strip() for p in bez_komentarzy.split(";") if p.strip()]


def setup_neo4j(reset: bool) -> None:
    with neo4j_driver().session(database=config.NEO4J_DATABASE) as s:
        if reset:
            # usuwanie partiami, żeby nie przepełnić pamięci transakcji
            s.run("MATCH (n) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS").consume()
        for polecenie in polecenia_cypher((config.ROOT / "neo4j" / "01_ograniczenia.cypher").read_text(encoding="utf-8")):
            s.run(polecenie).consume()
    print("  Neo4j: ograniczenia unikalności i indeksy")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="usuń istniejące dane i struktury")
    parser.add_argument("--tylko", choices=["sql", "mongo", "neo4j"], action="append",
                        help="tylko wybrane bazy (można powtórzyć)")
    args = parser.parse_args()
    cele = args.tylko or ["sql", "mongo", "neo4j"]
    print("Tworzenie struktur baz danych...")
    if "sql" in cele:
        setup_postgres(args.reset)
    if "mongo" in cele:
        setup_mongo(args.reset)
    if "neo4j" in cele:
        setup_neo4j(args.reset)
    print("Gotowe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
