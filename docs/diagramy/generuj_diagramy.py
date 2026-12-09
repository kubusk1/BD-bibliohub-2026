"""Generuje diagramy (Graphviz): ERD, model grafu, architekturę.

    cd docs/diagramy && python generuj_diagramy.py     # wymaga programu `dot`
Gotowe pliki PNG są w repozytorium – Graphviz potrzebny tylko do zmian.
"""
import subprocess

# ------------------------------------------------------------------ ERD
TABELE = {
    "miasta": [("miasto_id", "PK"), ("nazwa", "UQ"), ("wojewodztwo", "")],
    "filie": [("filia_id", "PK"), ("nazwa", "UQ"), ("miasto_id", "FK"), ("ulica", ""), ("kod_pocztowy", "CK")],
    "typy_czytelnikow": [("typ", "PK"), ("max_dni", "CK"), ("max_wypozyczen", "CK"), ("kaucja_za_egz", "CK")],
    "czytelnicy": [("czytelnik_id", "PK"), ("numer_karty", "UQ CK"), ("imie", ""), ("nazwisko", ""),
                   ("email", "UQ CK"), ("telefon", ""), ("typ", "FK"), ("data_rejestracji", ""), ("aktywny", "")],
    "adresy": [("adres_id", "PK"), ("czytelnik_id", "FK UQ1"), ("rodzaj", "CK UQ1"), ("ulica", ""),
               ("kod_pocztowy", "CK"), ("miasto_id", "FK")],
    "publikacje": [("publikacja_id", "PK"), ("tytul", ""), ("typ", "CK"), ("rok_wydania", "CK"), ("wartosc", "CK")],
    "egzemplarze": [("egzemplarz_id", "PK"), ("publikacja_id", "FK"), ("filia_id", "FK"), ("numer_inwentarzowy", "UQ"),
                    ("stan_techniczny", "CK"), ("status", "CK"), ("data_nabycia", "")],
    "rezerwacje": [("rezerwacja_id", "PK"), ("egzemplarz_id", "FK EX"), ("czytelnik_id", "FK"), ("data_od", "EX"),
                   ("data_do", "EX CK"), ("status", "CK"), ("data_zwrotu", "CK"), ("utworzono", "")],
    "wypozyczenia": [("wypozyczenie_id", "PK"), ("czytelnik_id", "FK"), ("filia_id", "FK"), ("data_wypozyczenia", "")],
    "pozycje_wypozyczen": [("pozycja_id", "PK"), ("wypozyczenie_id", "FK²"), ("czytelnik_id", "FK²"),
                           ("rezerwacja_id", "FK² UQ"), ("kaucja", "CK")],
    "kary": [("kara_id", "PK"), ("rezerwacja_id", "FK² UQ1"), ("czytelnik_id", "FK²"), ("powod", "CK UQ1"),
             ("kwota", "CK"), ("data_naliczenia", "")],
    "platnosci": [("platnosc_id", "PK"), ("czytelnik_id", "FK"), ("wypozyczenie_id", "FK² (null)"),
                  ("kara_id", "FK² (null)"), ("kwota", "CK"), ("metoda", "CK"), ("data_platnosci", "")],
    "outbox": [("outbox_id", "PK"), ("typ_zdarzenia", ""), ("agregat", ""), ("agregat_id", ""), ("payload", "jsonb"),
               ("utworzono", ""), ("przetworzono", ""), ("proby", ""), ("nastepna_proba", ""), ("ostatni_blad", "")],
}
RELACJE = [("filie", "miasta"), ("adresy", "czytelnicy"), ("adresy", "miasta"), ("czytelnicy", "typy_czytelnikow"),
           ("egzemplarze", "publikacje"), ("egzemplarze", "filie"), ("rezerwacje", "egzemplarze"),
           ("rezerwacje", "czytelnicy"), ("wypozyczenia", "czytelnicy"), ("wypozyczenia", "filie"),
           ("pozycje_wypozyczen", "wypozyczenia"), ("pozycje_wypozyczen", "rezerwacje"), ("kary", "rezerwacje"),
           ("platnosci", "czytelnicy"), ("platnosci", "wypozyczenia"), ("platnosci", "kary")]


def erd() -> str:
    out = ['digraph ERD {',
           '  graph [rankdir=LR, nodesep=0.3, ranksep=0.8, fontname="DejaVu Sans", pad=0.2];',
           '  node [shape=plaintext, fontname="DejaVu Sans", fontsize=10];',
           '  edge [arrowhead=crow, arrowtail=tee, dir=both, color="#5b7fa6"];']
    for t, kolumny in TABELE.items():
        tlo = "#fff1cc" if t == "outbox" else "#dbe8f6"
        wiersze = "".join(
            f'<tr><td align="left">{"<b>" + k + "</b>" if "PK" in o else k}</td>'
            f'<td align="left"><font color="#777777" point-size="8">{o or " "}</font></td></tr>'
            for k, o in kolumny)
        out.append(f'  {t} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="#5b7fa6">'
                   f'<tr><td colspan="2" bgcolor="{tlo}"><b>{t}</b></td></tr>{wiersze}</table>>];')
    for a, b in RELACJE:
        out.append(f"  {b} -> {a};")
    out.append('  label="PK – klucz główny · FK – klucz obcy (FK² – złożony, razem z czytelnik_id) · UQ – UNIQUE · '
               'CK – CHECK · EX – EXCLUDE (brak nakładania terminów)"; labelloc=b; fontsize=10;')
    out.append("}")
    return "\n".join(out)


# ------------------------------------------------------------------ graf
GRAF = r'''digraph GRAF {
  graph [rankdir=LR, fontname="DejaVu Sans", pad=0.3, nodesep=0.6, ranksep=1.1];
  node [shape=ellipse, style=filled, fontname="DejaVu Sans", fontsize=11, penwidth=1.5];
  edge [fontname="DejaVu Sans", fontsize=9, color="#555555"];
  Czytelnik  [fillcolor="#f6d5c3", label="Czytelnik\n{czytelnik_id, imie,\nnazwisko, typ}"];
  Publikacja [fillcolor="#d5e8d4", label="Publikacja\n{publikacja_id,\ntytul, typ, rok}"];
  Kategoria  [fillcolor="#e1d5e7", label="Kategoria\n(dziedzina)\n{nazwa}"];
  Autor      [fillcolor="#fff2cc", label="Autor\n{autor_id, imie,\nnazwisko, afiliacja}"];
  Miasto     [fillcolor="#dae8fc", label="Miasto\n{miasto_id, nazwa}"];
  Filia      [fillcolor="#cce5ff", label="Filia\n{filia_id, nazwa}"];
  Czytelnik -> Publikacja [label="WYPOZYCZYL\n{rezerwacja_id, data, dni, zwrocono}"];
  Czytelnik -> Publikacja [label="ZAREZERWOWAL\n{rezerwacja_id, data_od, data_do}"];
  Czytelnik -> Publikacja [label="OCENIL {ocena, data}"];
  Publikacja -> Publikacja [label="CYTUJE"];
  Publikacja -> Kategoria [label="NALEZY_DO"];
  Autor -> Publikacja [label="NAPISAL {kolejnosc, rola}"];
  Czytelnik -> Miasto [label="MIESZKA_W"];
  Filia -> Miasto [label="W_MIESCIE"];
  Filia -> Publikacja [label="POSIADA {liczba_egz}"];
  Miasto -> Miasto [label="POLACZENIE {km}"];
}'''

# ------------------------------------------------------------------ architektura
ARCHITEKTURA = r'''digraph ARCH {
  graph [rankdir=TB, fontname="DejaVu Sans", pad=0.3, nodesep=0.5, ranksep=0.6];
  node [shape=box, style="rounded,filled", fontname="DejaVu Sans", fontsize=11, fillcolor="#f5f5f5", color="#888888"];
  edge [fontname="DejaVu Sans", fontsize=9, color="#555555"];
  klient [label="Klient: przeglądarka (Swagger /docs), curl, skrypt demo"];
  api [label="Aplikacja BiblioHub (Python, FastAPI)\nstrona publikacji · najbliższa filia · profil czytelnika · wypożyczenia · raporty", fillcolor="#ffffff"];
  pg [label="PostgreSQL – źródło prawdy\nczytelnicy, egzemplarze, rezerwacje,\nwypożyczenia, kary, płatności\n+ tabela OUTBOX", fillcolor="#dbe8f6", color="#5b7fa6", penwidth=2];
  mongo [label="MongoDB\npublikacje (opis, parametry),\nrecenzje, zdarzenia (TTL 90 dni)", fillcolor="#d5e8d4"];
  neo [label="Neo4j\nrekomendacje, cytowania,\nwspółautorstwo, odległości filii", fillcolor="#f6d5c3"];
  worker [label="Proces synchronizacji (app.sync)\nczyta OUTBOX, zapisuje idempotentnie,\nponawia przy błędach", fillcolor="#fff1cc"];
  rec [label="uzgodnij.py\n(okresowa rekoncyliacja)", fillcolor="#fff1cc"];
  klient -> api [dir=both];
  api -> pg [label="transakcje (ACID)", dir=both];
  api -> mongo [label="odczyt + zdarzenia\nanalityczne", dir=both];
  api -> neo [label="odczyt\nrekomendacji", dir=both];
  pg -> worker [label="OUTBOX\n(po COMMIT)", style=dashed, color="#5b7fa6"];
  worker -> mongo [label="zdarzenia", style=dashed, color="#5b7fa6"];
  worker -> neo [label="MERGE relacji", style=dashed, color="#5b7fa6"];
  rec -> neo [style=dotted]; rec -> mongo [style=dotted]; pg -> rec [style=dotted];
  {rank=same; mongo; pg; neo}
}'''


def renderuj(nazwa: str, zrodlo: str) -> None:
    with open(f"{nazwa}.dot", "w", encoding="utf-8") as f:
        f.write(zrodlo)
    subprocess.run(["dot", "-Tpng", "-Gdpi=170", f"{nazwa}.dot", "-o", f"{nazwa}.png"], check=True)
    print(f"{nazwa}.png")


if __name__ == "__main__":
    renderuj("erd", erd())
    renderuj("graf", GRAF)
    renderuj("architektura", ARCHITEKTURA)
