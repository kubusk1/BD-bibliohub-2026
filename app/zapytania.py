"""Wczytywanie nazwanych zapytań z plików .sql i .cypher.

Format bloku:
    -- name: nazwa_zapytania        (w .cypher: // name: ...)
    -- opis: krótki opis
    SELECT ...;
"""
import re
from functools import lru_cache
from pathlib import Path

from app.config import ROOT

_WZORZEC = re.compile(r"^(?:--|//)\s*name:\s*(\w+)\s*$", re.MULTILINE)


def _parsuj(plik: Path) -> dict[str, dict]:
    tekst = plik.read_text(encoding="utf-8")
    trafienia = list(_WZORZEC.finditer(tekst))
    wynik = {}
    for i, m in enumerate(trafienia):
        koniec = trafienia[i + 1].start() if i + 1 < len(trafienia) else len(tekst)
        blok = tekst[m.end():koniec].strip()
        opis = ""
        linie = []
        for linia in blok.splitlines():
            s = linia.strip()
            if s.startswith(("-- opis:", "// opis:")):
                opis = s.split(":", 1)[1].strip()
            elif s.startswith(("-- ===", "// ===")):
                continue
            else:
                linie.append(linia)
        zapytanie = "\n".join(linie).strip().rstrip(";").strip()
        wynik[m.group(1)] = {"nazwa": m.group(1), "opis": opis, "zapytanie": zapytanie}
    return wynik


@lru_cache
def sql_raporty() -> dict[str, dict]:
    return _parsuj(ROOT / "sql" / "10_raporty.sql")


@lru_cache
def cypher() -> dict[str, dict]:
    return _parsuj(ROOT / "neo4j" / "zapytania.cypher")


def cypher_q(nazwa: str) -> str:
    return cypher()[nazwa]["zapytanie"]
