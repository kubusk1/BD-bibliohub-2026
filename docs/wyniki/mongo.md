# Wyniki agregacji – MongoDB

_Wygenerowano: 2026-12-08 19:16_

## oceny_publikacji

Średnia ocena i liczba recenzji na publikację ($group, $lookup, $unwind)

| liczba | publikacja_id | tytul | typ | srednia | piatek | jedynek |
|---|---|---|---|---|---|---|
| 7 | 110 | Repetytorium: biochemia | ebook | 5 | 7 | 0 |
| 8 | 56 | Marketing w świetle badań empirycznych | artykul | 4.88 | 7 | 0 |
| 22 | 79 | Dzieje i Źródła – rocznik 2020 | czasopismo | 4.82 | 18 | 0 |
| 5 | 148 | Historia gospodarcza krok po kroku | ebook | 4.80 | 4 | 0 |
| 5 | 69 | Przegląd Prawniczy Akademicki – rocznik 2016 | czasopismo | 4.80 | 4 | 0 |
| 5 | 132 | Etyka. Kompendium | ebook | 4.80 | 4 | 0 |
| 13 | 124 | Wybrane zagadnienia: genetyka | ksiazka | 4.69 | 9 | 0 |
| 9 | 149 | Studia Matematyczne Południa – rocznik 2019 | czasopismo | 4.67 | 7 | 0 |
| 9 | 130 | Studia Filozoficzne Południa – rocznik 2024 | czasopismo | 4.67 | 7 | 0 |
| 6 | 119 | Economics: a systematic review (ekonometria) | artykul | 4.67 | 4 | 0 |
| 8 | 141 | Wybrane zagadnienia: ewolucjonizm | ksiazka | 4.62 | 5 | 0 |
| 15 | 60 | Etyka w praktyce | ksiazka | 4.60 | 9 | 0 |

_… pokazano 12 z 15 wierszy_

## lejek

Lejek wyświetlenie → koszyk → wypożyczenie wg kategorii, 30 dni ($group, $lookup, $reduce)

| kategoria | wyswietlili | dodali_do_koszyka | wypozyczyli | konwersja_koszyk_proc | konwersja_wypozyczenie_proc |
|---|---|---|---|---|---|
| artykul | 187 | 57 | 0 | 30.50 | 0 |
| czasopismo | 153 | 62 | 38 | 40.50 | 61.30 |
| ebook | 149 | 48 | 0 | 32.20 | 0 |
| ksiazka | 224 | 155 | 87 | 69.20 | 56.10 |

## top_frazy

Najpopularniejsze wyszukiwane frazy w tygodniach ($group, $isoWeek, $slice)

| wyszukiwan | tydzien | top |
|---|---|---|
| 110 | 2026-W46 | [{"fraza": "genetyka", "liczba": 10}, {"fraza": "psychometria", "liczba": 9}, {"fraza":... |
| 168 | 2026-W47 | [{"fraza": "neurologia", "liczba": 19}, {"fraza": "historia polski", "liczba": 14}, {"f... |
| 161 | 2026-W48 | [{"fraza": "termodynamika", "liczba": 15}, {"fraza": "bezpieczeństwo systemów", "liczba... |
| 61 | 2026-W49 | [{"fraza": "genetyka", "liczba": 6}, {"fraza": "termodynamika", "liczba": 6}, {"fraza":... |

## przekroj_katalogu.wg_typu

Przekrój katalogu ($facet, $bucket, $unwind) – faseta wg_typu

| _id | liczba |
|---|---|
| ksiazka | 94 |
| artykul | 57 |
| czasopismo | 36 |
| ebook | 33 |

## przekroj_katalogu.wg_okresu_wydania

Przekrój katalogu ($facet, $bucket, $unwind) – faseta wg_okresu_wydania

| _id | liczba | sredni_rok |
|---|---|---|
| 1990 | 17 | 1997 |
| 2000 | 29 | 2005 |
| 2010 | 40 | 2012 |
| 2015 | 49 | 2017 |
| 2020 | 85 | 2023 |

## przekroj_katalogu.wg_sredniej_oceny

Przekrój katalogu ($facet, $bucket, $unwind) – faseta wg_sredniej_oceny

| _id | liczba |
|---|---|
| 2 | 12 |
| 3 | 46 |
| 3.50 | 37 |
| 4 | 66 |
| 4.50 | 52 |

## przekroj_katalogu.top_slowa_kluczowe

Przekrój katalogu ($facet, $bucket, $unwind) – faseta top_slowa_kluczowe

| _id | liczba |
|---|---|
| fizyka | 26 |
| biologia | 24 |
| prawo | 24 |
| psychologia | 23 |
| ekonomia | 21 |
| filozofia | 18 |
| medycyna | 18 |
| historia | 17 |
| ewolucjonizm | 16 |
| filologia polska | 15 |

## przekroj_katalogu.wg_jezyka

Przekrój katalogu ($facet, $bucket, $unwind) – faseta wg_jezyka

| _id | liczba |
|---|---|
| pl | 202 |
| en | 18 |

## ranking_autorow

Ranking autorów ($unwind po zagnieżdżonej tablicy autorów)

| autor | publikacji | typy | dziedziny | autor_id | srednia_ocen |
|---|---|---|---|---|---|
| Klara Reszke | 7 | ["ksiazka", "artykul", "ebook"] | ["prawo"] | 164 | 4.28 |
| Aniela Wojsa | 6 | ["artykul", "czasopismo", "ksiazka"] | ["biologia"] | 65 | 3.83 |
| Marianna Fraszczyk | 5 | ["artykul", "ksiazka"] | ["ekonomia"] | 235 | 4.36 |
| Aniela Klamka | 5 | ["ksiazka", "czasopismo"] | ["biologia"] | 5 | 4.30 |
| Rozalia Rup | 5 | ["artykul", "ksiazka", "czasopismo", "ebook"] | ["prawo"] | 56 | 4.29 |
| Kamil Danilczuk | 5 | ["czasopismo", "ksiazka"] | ["fizyka"] | 87 | 4.24 |
| Adrian Błaszyk | 5 | ["ksiazka", "artykul"] | ["matematyka"] | 158 | 3.82 |
| Franciszek Zieja | 5 | ["ksiazka", "ebook", "czasopismo"] | ["psychologia"] | 179 | 3.75 |
| Michał Sypek | 5 | ["ksiazka", "czasopismo", "artykul"] | ["fizyka"] | 231 | 3.55 |
| Józef Kuczak | 4 | ["ksiazka", "czasopismo", "ebook"] | ["medycyna"] | 114 | 4.29 |

## szukaj_ksiazki

Wyszukiwarka: książki w twardej oprawie, co najmniej 300 stron – filtr: {"typ": "ksiazka", "parametry.oprawa": "twarda", "parametry.liczba_stron": {"$gte": 300}}

| sql_id | tytul | typ | rok | parametry |
|---|---|---|---|---|
| 154 | Wybrane zagadnienia: optyka | ksiazka | 2009 | {"wydawnictwo": "Wydawnictwo Naukowe Wisła", "liczba_stron": 323, "oprawa": "twarda"} |
| 36 | Wybrane zagadnienia: archeologia | ksiazka | 2008 | {"wydawnictwo": "Oficyna Wierchy", "liczba_stron": 410, "oprawa": "twarda"} |
| 135 | Termodynamika. Kompendium wiedzy | ksiazka | 2003 | {"wydawnictwo": "Wydawnictwo Naukowe Wisła", "liczba_stron": 347, "oprawa": "twarda"} |
| 168 | Historia XX wieku. Kompendium wiedzy | ksiazka | 2003 | {"wydawnictwo": "Oficyna Wierchy", "liczba_stron": 309, "oprawa": "twarda"} |
| 204 | Psychologia rozwojowa. Kompendium wiedzy | ksiazka | 2003 | {"wydawnictwo": "Wydawnictwo Uczelniane BiblioHub", "liczba_stron": 379, "oprawa": "twa... |
| 169 | Historia gospodarcza. Ćwiczenia i zadania | ksiazka | 2002 | {"wydawnictwo": "Wydawnictwo Akademickie Wawel", "liczba_stron": 333, "oprawa": "twarda"} |

## szukaj_ebooki

Wyszukiwarka: e-booki w formacie EPUB bez DRM – filtr: {"typ": "ebook", "parametry.formaty": {"$elemMatch": {"format": "EPUB"}}, "parametry.drm": false}

| sql_id | tytul | typ | rok | parametry |
|---|---|---|---|---|
| 139 | Historia Polski. Kompendium | ebook | 2026 | {"formaty": [{"format": "PDF", "rozmiar_mb": 44.7}, {"format": "EPUB", "rozmiar_mb": 30... |
| 155 | Repetytorium: kardiologia | ebook | 2026 | {"formaty": [{"format": "MOBI", "rozmiar_mb": 6.4}, {"format": "EPUB", "rozmiar_mb": 20... |
| 49 | Algorytmy i struktury danych. Kompendium | ebook | 2025 | {"formaty": [{"format": "EPUB", "rozmiar_mb": 23.9}, {"format": "MOBI", "rozmiar_mb": 1... |
| 22 | Repetytorium: biologia komórki | ebook | 2023 | {"formaty": [{"format": "PDF", "rozmiar_mb": 5.7}, {"format": "MOBI", "rozmiar_mb": 6.0... |
| 86 | Teoria literatury. Przewodnik dla studentów | ebook | 2022 | {"formaty": [{"format": "EPUB", "rozmiar_mb": 33.5}, {"format": "PDF", "rozmiar_mb": 29... |
| 156 | Neurologia – notatki z wykładów | ebook | 2021 | {"formaty": [{"format": "EPUB", "rozmiar_mb": 26.8}, {"format": "PDF", "rozmiar_mb": 19... |

## szukaj_tekst

Wyszukiwarka pełnotekstowa: „bazy danych” – filtr: {"$text": {"$search": "bazy danych"}}

| sql_id | tytul | typ | rok | trafnosc | parametry |
|---|---|---|---|---|---|
| 34 | Bazy danych. Kompendium wiedzy | ksiazka | 2022 | 21.71 | {"wydawnictwo": "Oficyna Wierchy", "liczba_stron": 318, "oprawa": "miekka"} |
| 71 | Zarys problematyki: bezpieczeństwo systemów | ksiazka | 2000 | 11.99 | {"wydawnictwo": "Wydawnictwo Uczelniane BiblioHub", "liczba_stron": 367, "oprawa": "mie... |
| 49 | Algorytmy i struktury danych. Kompendium | ebook | 2025 | 9.95 | {"formaty": [{"format": "EPUB", "rozmiar_mb": 23.9}, {"format": "MOBI", "rozmiar_mb": 1... |
| 163 | Computer science: an empirical analysis (algorytmy i struktury danych) | artykul | 2013 | 9.51 | {"licencja": "CC BY 4.0"} |
| 55 | Sieci komputerowe. Ćwiczenia i zadania | ksiazka | 2018 | 8.56 | {"wydawnictwo": "Wydawnictwo Akademickie Wawel", "liczba_stron": 242, "oprawa": "miekka"} |
| 24 | Systemy rozproszone. Kompendium wiedzy | ksiazka | 2006 | 3.65 | {"wydawnictwo": "Oficyna Wierchy", "liczba_stron": 137, "oprawa": "miekka"} |
