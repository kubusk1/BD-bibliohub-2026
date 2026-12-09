# Wyniki zapytań – Neo4j

_Wygenerowano: 2026-12-08 19:16_

Parametry: `czytelnik_id` = 105, `publikacja_id` = 25, `koszyk` = [25, 95], `limit` = 8, `autor_a` = 73, `autor_b` = 61

## czytali_tez

Q1. "Czytelnicy, którzy wypożyczyli X, wypożyczyli też…" – ranking wg liczby wspólnych czytelników, bez pozycji, które czytelnik już ma

| publikacja_id | tytul | typ | wspolnych_czytelnikow |
|---|---|---|---|
| 24 | Systemy rozproszone. Kompendium wiedzy | ksiazka | 30 |
| 79 | Dzieje i Źródła – rocznik 2020 | czasopismo | 26 |
| 67 | Teoria literatury. Kompendium wiedzy | ksiazka | 24 |
| 136 | Fizyka ciała stałego. Kompendium wiedzy | ksiazka | 22 |
| 7 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | czasopismo | 20 |
| 58 | Psychologia w Badaniach – rocznik 2022 | czasopismo | 19 |
| 45 | Kardiologia w praktyce | ksiazka | 17 |
| 175 | Teoria grafów. Podręcznik akademicki | ksiazka | 17 |

## powiazane_z_koszykiem

Q2. Lektury powiązane cytowaniami z pozycjami w koszyku – także pośrednio (do 2 kroków), ze średnią oceną (OPTIONAL MATCH)

| publikacja_id | tytul | typ | krokow | powiazanych_z_koszyka | srednia_ocena |
|---|---|---|---|---|---|
| 76 | Makroekonomia. Ćwiczenia i zadania | ksiazka | 1 | 2 | 4.33 |
| 220 | Zarys problematyki: historia gospodarcza | ksiazka | 1 | 2 | 4.13 |
| 31 | Psychologia społeczna – teoria i zastosowania | ksiazka | 1 | 2 | 3.67 |
| 172 | Anatomia: przegląd literatury | artykul | 1 | 2 | 3 |
| 147 | Medicine: a comparative study (kardiologia) | artykul | 1 | 2 | 3 |
| 207 | Neuropsychologia krok po kroku | ebook | 1 | 1 | 5 |
| 16 | Perspektywy rozwoju: mikroekonomia | artykul | 1 | 1 | 5 |
| 56 | Marketing w świetle badań empirycznych | artykul | 1 | 1 | 4.88 |

## podobni_czytelnicy

Q3. 5 najbardziej podobnych czytelników – współczynnik Jaccarda wspólnie wypożyczonych publikacji + zgodność ocen

| czytelnik_id | czytelnik | typ | wspolnych_publikacji | jaccard | wspolnie_ocenionych | srednia_roznica_ocen |
|---|---|---|---|---|---|---|
| 228 | Jeremi Koćwin | student | 20 | 0.33 | 6 | 0.17 |
| 181 | Adrian Gierasimiuk | zewnetrzny | 18 | 0.32 | 3 | 0 |
| 284 | Sylwia Budner | doktorant | 17 | 0.30 | 7 | 1 |
| 13 | Konstanty Straszak | doktorant | 14 | 0.29 | 6 | 1.17 |
| 80 | Elżbieta Kałek | pracownik | 14 | 0.29 | 4 | 0.75 |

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
| 79 | Dzieje i Źródła – rocznik 2020 | czasopismo | 9 | 383 | 9 | 401 |
| 5 | Współczesne kierunki: prawo administracyjne | ksiazka | 10 | 268 | 48 | 364 |
| 7 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | czasopismo | 6 | 346 | 6 | 358 |
| 136 | Fizyka ciała stałego. Kompendium wiedzy | ksiazka | 9 | 338 | 4 | 346 |
| 212 | Logos i Etos – rocznik 2023 | czasopismo | 6 | 207 | 45 | 297 |
| 67 | Teoria literatury. Kompendium wiedzy | ksiazka | 8 | 270 | 3 | 276 |
| 105 | Filozofia umysłu. Ćwiczenia i zadania | ksiazka | 7 | 160 | 45 | 250 |
| 125 | Acta Physica Cracoviensia Fictiva – rocznik 2022 | czasopismo | 7 | 226 | 11 | 248 |

## popularne_w_dziedzinach

Q7. Rekomendacje „na start” – najpopularniejsze publikacje w dziedzinach, w których czytelnik wypożyczał/oceniał (OPTIONAL MATCH)

| publikacja_id | tytul | dziedzina | wypozyczen |
|---|---|---|---|
| 5 | Współczesne kierunki: prawo administracyjne | prawo | 78 |
| 24 | Systemy rozproszone. Kompendium wiedzy | informatyka | 70 |
| 34 | Bazy danych. Kompendium wiedzy | informatyka | 59 |
| 175 | Teoria grafów. Podręcznik akademicki | informatyka | 48 |
| 212 | Logos i Etos – rocznik 2023 | filozofia | 33 |
| 190 | Ekologia. Podręcznik akademicki | informatyka | 26 |
| 105 | Filozofia umysłu. Ćwiczenia i zadania | filozofia | 21 |
| 137 | Historia filozofii. Podręcznik akademicki | filozofia | 21 |

## najczesciej_cytowane_w_dziedzinach

Q8. Najczęściej cytowane publikacje w każdej dziedzinie (TOP 3) z liczbą cytowań i średnią oceną – agregacje, WITH, OPTIONAL MATCH

| dziedzina | cytowan_w_dziedzinie | top3 |
|---|---|---|
| prawo | 61 | [{"cytowan": 13, "tytul": "Prawo cywilne. Kompendium wiedzy", "ocena": 3.16}, {"cytowan... |
| biologia | 59 | [{"cytowan": 11, "tytul": "Wybrane zagadnienia: genetyka", "ocena": 4.69}, {"cytowan": ... |
| fizyka | 57 | [{"cytowan": 10, "tytul": "Astrofizyka. Kompendium wiedzy", "ocena": 4.4}, {"cytowan": ... |
| ekonomia | 49 | [{"cytowan": 15, "tytul": "Rynki kapitałowe w praktyce", "ocena": 3.39}, {"cytowan": 12... |
| filologia polska | 42 | [{"cytowan": 18, "tytul": "Uwagi o zastosowaniach: literatura romantyzmu", "ocena": 3.5... |
| matematyka | 41 | [{"cytowan": 15, "tytul": "Rynki kapitałowe w praktyce", "ocena": 3.39}, {"cytowan": 5,... |
| informatyka | 39 | [{"cytowan": 15, "tytul": "Psychometria. Ćwiczenia i zadania", "ocena": 3.97}, {"cytowa... |
| psychologia | 39 | [{"cytowan": 15, "tytul": "Psychometria. Ćwiczenia i zadania", "ocena": 3.97}, {"cytowa... |
| chemia | 32 | [{"cytowan": 5, "tytul": "Chemia organiczna. Ćwiczenia i zadania", "ocena": 3.75}, {"cy... |
| historia | 30 | [{"cytowan": 5, "tytul": "Historia XX wieku. Wydanie rozszerzone", "ocena": 3.4}, {"cyt... |
| medycyna | 29 | [{"cytowan": 7, "tytul": "Kardiologia w praktyce", "ocena": 4.45}, {"cytowan": 4, "tytu... |
| filozofia | 29 | [{"cytowan": 6, "tytul": "Etyka w praktyce", "ocena": 4.6}, {"cytowan": 4, "tytul": "Ph... |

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
| Wieliczka | 19 | 0 | 389 | 20.50 |
| Myślenice | 19 | 0 | 347 | 18.30 |
| Chrzanów | 16 | 0 | 135 | 8.40 |
| Bochnia | 14 | 0 | 259 | 18.50 |
| Zakopane | 10 | 0 | 104 | 10.40 |
| Olkusz | 9 | 0 | 116 | 12.90 |
| Gorlice | 7 | 0 | 52 | 7.40 |
| Bielsko-Biała | 7 | 0 | 99 | 14.10 |
| Rzeszów | 2 | 0 | 86 | 43 |
| Nowy Sącz | 29 | 1 | 332 | 11.40 |
| Tarnów | 27 | 1 | 488 | 18.10 |
| Nowy Targ | 14 | 1 | 196 | 14 |

_… pokazano 12 z 16 wierszy_
