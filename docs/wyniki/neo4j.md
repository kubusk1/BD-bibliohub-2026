# Wyniki zapytań – Neo4j

_Wygenerowano: 2026-12-10 00:40_

Parametry: `czytelnik_id` = 105, `publikacja_id` = 25, `koszyk` = [25, 67], `limit` = 8, `autor_a` = 73, `autor_b` = 61

## czytali_tez

Q1. "Czytelnicy, którzy wypożyczyli X, wypożyczyli też…" – ranking wg liczby wspólnych czytelników, bez pozycji, które czytelnik już ma

| publikacja_id | tytul | typ | wspolnych_czytelnikow |
|---|---|---|---|
| 24 | Systemy rozproszone. Kompendium wiedzy | ksiazka | 33 |
| 95 | Rynki kapitałowe w praktyce | ksiazka | 28 |
| 175 | Teoria grafów. Podręcznik akademicki | ksiazka | 27 |
| 7 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | czasopismo | 26 |
| 55 | Sieci komputerowe. Ćwiczenia i zadania | ksiazka | 24 |
| 10 | Zarys problematyki: biologia komórki | ksiazka | 22 |
| 34 | Bazy danych. Kompendium wiedzy | ksiazka | 20 |
| 143 | Psychologia rozwojowa – teoria i zastosowania | ksiazka | 20 |

## powiazane_z_koszykiem

Q2. Lektury powiązane cytowaniami z pozycjami w koszyku – także pośrednio (do 2 kroków), ze średnią oceną (OPTIONAL MATCH)

| publikacja_id | tytul | typ | krokow | powiazanych_z_koszyka | srednia_ocena |
|---|---|---|---|---|---|
| 132 | Etyka. Kompendium | ebook | 1 | 2 | 4.50 |
| 1 | Philosophy: an empirical analysis (epistemologia) | artykul | 1 | 2 | 3.33 |
| 18 | Uwagi o zastosowaniach: literatura romantyzmu | artykul | 1 | 2 | 3.24 |
| 199 | Ekologia. Podręcznik akademicki | ksiazka | 1 | 1 | 5 |
| 166 | Literatura romantyzmu. Wydanie rozszerzone | ksiazka | 1 | 1 | 4.70 |
| 121 | Perspektywy rozwoju: elektrodynamika | artykul | 1 | 1 | 4.50 |
| 220 | Zarys problematyki: historia gospodarcza | ksiazka | 1 | 1 | 4.50 |
| 71 | Zarys problematyki: bezpieczeństwo systemów | ksiazka | 1 | 1 | 4.33 |

## podobni_czytelnicy

Q3. 5 najbardziej podobnych czytelników – współczynnik Jaccarda wspólnie wypożyczonych publikacji + zgodność ocen

| czytelnik_id | czytelnik | typ | wspolnych_publikacji | jaccard | wspolnie_ocenionych | srednia_roznica_ocen |
|---|---|---|---|---|---|---|
| 181 | Adrian Gierasimiuk | zewnetrzny | 24 | 0.42 | 4 | 1.25 |
| 10 | Klara Kowaluk | zewnetrzny | 23 | 0.36 | 4 | 1.25 |
| 113 | Marcin Gogacz | student | 16 | 0.35 | 6 | 1.33 |
| 284 | Sylwia Budner | doktorant | 18 | 0.33 | 7 | 1 |
| 13 | Konstanty Straszak | doktorant | 15 | 0.33 | 5 | 1.20 |

## najblizsza_filia_z_publikacja

Q4. Najbliższa filia posiadająca publikację – suma km po relacjach ścieżki (reduce), ścieżki zmiennej długości

| filia_id | filia | miasto | egzemplarzy | km | trasa |
|---|---|---|---|---|---|
| 1 | Biblioteka Główna | Kraków | 5 | 0 | ["Kraków"] |
| 2 | Filia Nauk Ścisłych | Kraków | 3 | 0 | ["Kraków"] |
| 4 | Filia Tarnów | Tarnów | 1 | 85 | ["Kraków", "Bochnia", "Tarnów"] |
| 9 | Filia Kielce | Kielce | 1 | 115 | ["Kraków", "Kielce"] |

## filie_wg_odleglosci

Q5. Wszystkie filie uporządkowane wg odległości od miejsca zamieszkania czytelnika (dla funkcji przekrojowej z SQL)

| filia_id | filia | miasto | skad | km |
|---|---|---|---|---|
| 1 | Biblioteka Główna | Kraków | Kraków | 0 |
| 2 | Filia Nauk Ścisłych | Kraków | Kraków | 0 |
| 3 | Filia Medyczna | Kraków | Kraków | 0 |
| 6 | Filia Oświęcim | Oświęcim | Kraków | 65 |
| 8 | Filia Katowice | Katowice | Kraków | 80 |
| 4 | Filia Tarnów | Tarnów | Kraków | 85 |
| 7 | Filia Nowy Targ | Nowy Targ | Kraków | 90 |
| 5 | Filia Nowy Sącz | Nowy Sącz | Kraków | 110 |
| 9 | Filia Kielce | Kielce | Kraków | 115 |

## rekomendacje_dla_czytelnika

Q6. Rekomendacje do profilu – filtrowanie kolaboracyjne (20 najbardziej podobnych czytelników) wzmocnione zgodnością dziedzin

| publikacja_id | tytul | typ | polecajacych | wynik_wspolpracy | zgodnosc_dziedzin | wynik |
|---|---|---|---|---|---|---|
| 10 | Zarys problematyki: biologia komórki | ksiazka | 8 | 550 | 6 | 562 |
| 95 | Rynki kapitałowe w praktyce | ksiazka | 9 | 458 | 10 | 478 |
| 7 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | czasopismo | 7 | 389 | 13 | 415 |
| 124 | Wybrane zagadnienia: genetyka | ksiazka | 7 | 391 | 6 | 403 |
| 136 | Fizyka ciała stałego. Kompendium wiedzy | ksiazka | 7 | 366 | 7 | 380 |
| 24 | Systemy rozproszone. Kompendium wiedzy | ksiazka | 9 | 363 | 5 | 373 |
| 202 | Rocznik Ekologiczny – rocznik 2018 | czasopismo | 7 | 327 | 6 | 339 |
| 55 | Sieci komputerowe. Ćwiczenia i zadania | ksiazka | 9 | 281 | 9 | 299 |

## popularne_w_dziedzinach

Q7. Rekomendacje „na start” – najpopularniejsze publikacje w dziedzinach, w których czytelnik wypożyczał/oceniał (OPTIONAL MATCH)

| publikacja_id | tytul | dziedzina | wypozyczen |
|---|---|---|---|
| 136 | Fizyka ciała stałego. Kompendium wiedzy | fizyka | 99 |
| 7 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | fizyka | 98 |
| 143 | Psychologia rozwojowa – teoria i zastosowania | prawo | 49 |
| 134 | Zarys problematyki: mechanika kwantowa | fizyka | 42 |
| 183 | Wybrane zagadnienia: prawo Unii Europejskiej | prawo | 40 |
| 8 | Zdrowie i Społeczeństwo – rocznik 2025 | fizyka | 36 |
| 116 | Prawo karne – teoria i zastosowania | prawo | 32 |
| 29 | Astrofizyka. Podręcznik akademicki | fizyka | 30 |

## najczesciej_cytowane_w_dziedzinach

Q8. Najczęściej cytowane publikacje w każdej dziedzinie (TOP 3) z liczbą cytowań i średnią oceną – agregacje, WITH, OPTIONAL MATCH

| dziedzina | cytowan_w_dziedzinie | top3 |
|---|---|---|
| prawo | 61 | [{"cytowan": 13, "tytul": "Prawo cywilne. Kompendium wiedzy", "ocena": 3.0}, {"cytowan"... |
| biologia | 59 | [{"cytowan": 11, "tytul": "Wybrane zagadnienia: genetyka", "ocena": 4.25}, {"cytowan": ... |
| fizyka | 57 | [{"cytowan": 10, "tytul": "Astrofizyka. Kompendium wiedzy", "ocena": 4.25}, {"cytowan":... |
| ekonomia | 49 | [{"cytowan": 15, "tytul": "Rynki kapitałowe w praktyce", "ocena": 3.57}, {"cytowan": 12... |
| filologia polska | 42 | [{"cytowan": 18, "tytul": "Uwagi o zastosowaniach: literatura romantyzmu", "ocena": 3.2... |
| matematyka | 41 | [{"cytowan": 15, "tytul": "Rynki kapitałowe w praktyce", "ocena": 3.57}, {"cytowan": 5,... |
| informatyka | 39 | [{"cytowan": 15, "tytul": "Psychometria. Ćwiczenia i zadania", "ocena": 3.88}, {"cytowa... |
| psychologia | 39 | [{"cytowan": 15, "tytul": "Psychometria. Ćwiczenia i zadania", "ocena": 3.88}, {"cytowa... |
| chemia | 32 | [{"cytowan": 5, "tytul": "Chemia organiczna. Ćwiczenia i zadania", "ocena": 3.6}, {"cyt... |
| historia | 30 | [{"cytowan": 5, "tytul": "Historia XX wieku. Wydanie rozszerzone", "ocena": 4.0}, {"cyt... |
| medycyna | 29 | [{"cytowan": 7, "tytul": "Kardiologia w praktyce", "ocena": 4.0}, {"cytowan": 4, "tytul... |
| filozofia | 29 | [{"cytowan": 6, "tytul": "Etyka w praktyce", "ocena": 4.35}, {"cytowan": 4, "tytul": "P... |

## autorzy_wspolpraca

Q9. Autorzy z największą liczbą współautorów i wspólnych prac

| autor_id | autor | prac | prac_zespolowych | wspolautorow |
|---|---|---|---|---|
| 235 | Marianna Fraszczyk | 5 | 5 | 11 |
| 158 | Adrian Błaszyk | 5 | 4 | 8 |
| 213 | Adrianna Guzdek | 4 | 4 | 8 |
| 139 | Sylwia Miszkiewicz | 4 | 4 | 8 |
| 181 | Jacek Merda | 4 | 4 | 8 |
| 11 | Wiktor Kaczka | 3 | 3 | 8 |
| 164 | Klara Reszke | 7 | 4 | 7 |
| 227 | Stanisław Świć | 4 | 4 | 7 |
| 127 | Ewelina Pysz | 4 | 3 | 7 |
| 188 | Oskar Rawa | 4 | 4 | 7 |

## stopien_wspolautorstwa

Q10. Najkrótsza ścieżka współautorstwa między dwoma autorami ("liczba Erdősa") – shortestPath, ścieżka zmiennej długości

| stopien | sciezka |
|---|---|
| 1 | ["Aniela Gałęza", "«Systemy rozproszone. Kompendium wiedzy»", "Kajetan Maszkiewicz"] |

## miasta_aktywnosc

Q11. Aktywność czytelników w miastach a sieć filii – gdzie warto otworzyć punkt (OPTIONAL MATCH, kilka agregacji)

| miasto | czytelnikow | filii | wypozyczen | wypozyczen_na_czytelnika |
|---|---|---|---|---|
| Wieliczka | 19 | 0 | 384 | 20.20 |
| Myślenice | 19 | 0 | 378 | 19.90 |
| Chrzanów | 16 | 0 | 144 | 9 |
| Bochnia | 14 | 0 | 284 | 20.30 |
| Zakopane | 10 | 0 | 103 | 10.30 |
| Olkusz | 9 | 0 | 149 | 16.60 |
| Gorlice | 7 | 0 | 51 | 7.30 |
| Bielsko-Biała | 7 | 0 | 104 | 14.90 |
| Rzeszów | 2 | 0 | 139 | 69.50 |
| Nowy Sącz | 29 | 1 | 356 | 12.30 |
| Tarnów | 27 | 1 | 498 | 18.40 |
| Nowy Targ | 14 | 1 | 199 | 14.20 |

_… pokazano 12 z 16 wierszy_
