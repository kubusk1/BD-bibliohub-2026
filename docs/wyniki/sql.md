# Wyniki zapytań – PostgreSQL

_Wygenerowano: 2026-12-08 19:16_

## przychod_miesieczny

Przychód miesięczny (kary i kaucje) z sumą narastającą w roku, zmianą m/m i średnią kroczącą 3 mies. (funkcje okna)

| miesiac | liczba_platnosci | z_kar | z_kaucji | razem | narastajaco_w_roku | zmiana_mm_proc | srednia_3m |
|---|---|---|---|---|---|---|---|
| 2025-12 | 48 | 274.31 | 780 | 1054.31 | 1054.31 | – | 1054.31 |
| 2026-01 | 69 | 444.25 | 1320 | 1764.25 | 1764.25 | 67.30 | 1409.28 |
| 2026-02 | 57 | 481.97 | 870 | 1351.97 | 3116.22 | -23.40 | 1390.18 |
| 2026-03 | 54 | 228.63 | 870 | 1098.63 | 4214.85 | -18.70 | 1404.95 |
| 2026-04 | 56 | 199.56 | 1200 | 1399.56 | 5614.41 | 27.40 | 1283.39 |
| 2026-05 | 61 | 331.16 | 840 | 1171.16 | 6785.57 | -16.30 | 1223.12 |
| 2026-06 | 65 | 353.94 | 1260 | 1613.94 | 8399.51 | 37.80 | 1394.89 |
| 2026-07 | 52 | 461.64 | 690 | 1151.64 | 9551.15 | -28.60 | 1312.25 |
| 2026-08 | 43 | 556.87 | 690 | 1246.87 | 10798.02 | 8.30 | 1337.48 |
| 2026-09 | 43 | 145.37 | 930 | 1075.37 | 11873.39 | -13.80 | 1157.96 |
| 2026-10 | 49 | 151.40 | 1200 | 1351.40 | 13224.79 | 25.70 | 1224.55 |
| 2026-11 | 44 | 245.77 | 600 | 845.77 | 14070.56 | -37.40 | 1090.85 |

_… pokazano 12 z 13 wierszy_

## najczesciej_wypozyczane

TOP 5 najczęściej wypożyczanych publikacji w każdym typie (ostatnie 12 mies.), ranking DENSE_RANK i udział w typie

| typ | miejsce | tytul | wypozyczen | czytelnikow | udzial_w_typie_proc |
|---|---|---|---|---|---|
| czasopismo | 1 | Dzieje i Źródła – rocznik 2020 | 65 | 38 | 10.42 |
| czasopismo | 2 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | 49 | 29 | 7.85 |
| czasopismo | 3 | Studia Filozoficzne Południa – rocznik 2024 | 33 | 23 | 5.29 |
| czasopismo | 4 | Acta Physica Cracoviensia Fictiva – rocznik 2022 | 31 | 24 | 4.97 |
| czasopismo | 5 | Ekonomia i Rynek – rocznik 2024 | 30 | 21 | 4.81 |
| ksiazka | 1 | Psychometria. Ćwiczenia i zadania | 103 | 61 | 4.76 |
| ksiazka | 2 | Rynki kapitałowe w praktyce | 90 | 47 | 4.16 |
| ksiazka | 3 | Teoria literatury. Kompendium wiedzy | 77 | 45 | 3.56 |
| ksiazka | 4 | Leksykon: inżynieria oprogramowania | 70 | 43 | 3.24 |
| ksiazka | 5 | Prawo cywilne. Kompendium wiedzy | 57 | 43 | 2.64 |

## wykorzystanie_egzemplarzy

Wykorzystanie egzemplarzy w poprzednim pełnym miesiącu – % dni wypożyczenia, ranking w filii i średnia filii (OVER)

| filia | miejsce_w_filii | tytul | egzemplarz_id | dni_wypozyczenia | dni_w_miesiacu | wykorzystanie_proc | srednia_filii_proc |
|---|---|---|---|---|---|---|---|
| Biblioteka Główna | 1 | Zdrowie i Społeczeństwo – rocznik 2025 | 18 | 30 | 30 | 100 | 42.20 |
| Biblioteka Główna | 1 | Zarys problematyki: biologia komórki | 24 | 30 | 30 | 100 | 42.20 |
| Biblioteka Główna | 1 | Historia Polski. Ćwiczenia i zadania | 54 | 30 | 30 | 100 | 42.20 |
| Filia Katowice | 1 | Zdrowie i Społeczeństwo – rocznik 2020 | 42 | 29 | 30 | 96.70 | 18.20 |
| Filia Katowice | 2 | Współczesne kierunki: prawo administracyjne | 7 | 28 | 30 | 93.30 | 18.20 |
| Filia Katowice | 3 | Wybrane zagadnienia: genetyka | 390 | 27 | 30 | 90 | 18.20 |
| Filia Kielce | 1 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | 15 | 30 | 30 | 100 | 27.20 |
| Filia Kielce | 1 | Elektrodynamika. Ćwiczenia i zadania | 194 | 30 | 30 | 100 | 27.20 |
| Filia Kielce | 1 | Termodynamika. Ćwiczenia i zadania | 342 | 30 | 30 | 100 | 27.20 |
| Filia Medyczna | 1 | Współczesne kierunki: prawo administracyjne | 2 | 30 | 30 | 100 | 28.80 |
| Filia Medyczna | 1 | Zarys problematyki: biologia komórki | 31 | 30 | 30 | 100 | 28.80 |
| Filia Medyczna | 1 | Medycyna Kliniczna Południa – rocznik 2022 | 209 | 30 | 30 | 100 | 28.80 |

_… pokazano 12 z 27 wierszy_

## wykorzystanie_filii

Średnie wykorzystanie egzemplarzy w filiach (poprzedni miesiąc) i odsetek egzemplarzy nieużywanych

| filia | egzemplarzy | srednie_wykorzystanie_proc | nieuzywane_proc |
|---|---|---|---|
| Biblioteka Główna | 206 | 42.20 | 34 |
| Filia Nauk Ścisłych | 106 | 38.40 | 33 |
| Filia Oświęcim | 38 | 36.80 | 42.10 |
| Filia Nowy Targ | 38 | 31 | 44.70 |
| Filia Nowy Sącz | 75 | 30 | 42.70 |
| Filia Medyczna | 80 | 28.80 | 45 |
| Filia Tarnów | 86 | 28.10 | 51.20 |
| Filia Kielce | 49 | 27.20 | 57.10 |
| Filia Katowice | 67 | 18.20 | 61.20 |

## zalegle_zwroty

Czytelnicy z zaległymi zwrotami – liczba przetrzymanych pozycji, naliczana kara i ranking dłużników (RANK OVER)

| miejsce | czytelnik_id | czytelnik | typ_czytelnika | przetrzymanych | max_dni_po_terminie | naliczana_kara_razem | tytuly |
|---|---|---|---|---|---|---|---|
| 1 | 238 | Jacek Trzcionka | student | 1 | 25 | 12.50 | Wybrane zagadnienia: prawo Unii Europejskiej |
| 2 | 301 | Bartek Sycz | pracownik | 2 | 12 | 12 | Fizyka ciała stałego. Kompendium wiedzy; Historia gospodarcza. Podręcznik akademicki |
| 3 | 289 | Olaf Łepek | student | 1 | 22 | 11 | Astrofizyka. Podręcznik akademicki |
| 4 | 80 | Elżbieta Kałek | pracownik | 1 | 18 | 9 | Prawo cywilne. Kompendium wiedzy |
| 5 | 15 | Sylwia Roter | student | 1 | 13 | 6.50 | Dzieje i Źródła – rocznik 2020 |
| 5 | 86 | Rafał Andrys | student | 1 | 13 | 6.50 | Studia Matematyczne Południa – rocznik 2019 |
| 5 | 225 | Marcel Nyk | student | 1 | 13 | 6.50 | Termodynamika. Ćwiczenia i zadania |
| 8 | 18 | Sebastian Jośko | student | 1 | 9 | 4.50 | Literatura romantyzmu. Wydanie rozszerzone |
| 8 | 36 | Grzegorz Roś | student | 1 | 9 | 4.50 | Zarys problematyki: finanse przedsiębiorstw |
| 8 | 115 | Ryszard Fiołek | doktorant | 1 | 9 | 4.50 | Prawo Unii Europejskiej. Ćwiczenia i zadania |
| 11 | 154 | Franciszek Krzyśków | student | 2 | 4 | 3.50 | Wybrane zagadnienia: genetyka; Astrofizyka w praktyce |
| 12 | 280 | Dagmara Rajman | student | 1 | 5 | 2.50 | Etyka w praktyce |

_… pokazano 12 z 20 wierszy_

## najaktywniejsi_czytelnicy_filii

3 najaktywniejszych czytelników w każdej filii (ROW_NUMBER) i kwartyl aktywności (NTILE)

| filia | nr | czytelnik | typ | wypozyczen | kwartyl |
|---|---|---|---|---|---|
| Biblioteka Główna | 1 | Dominik Małocha | student | 61 | 1 |
| Biblioteka Główna | 2 | Olga Guźniczak | zewnetrzny | 57 | 1 |
| Biblioteka Główna | 3 | Rozalia Straszak | student | 52 | 1 |
| Filia Katowice | 1 | Kornelia Potok | student | 37 | 1 |
| Filia Katowice | 2 | Adrianna Kustosz | student | 31 | 1 |
| Filia Katowice | 3 | Adrianna Pych | student | 28 | 1 |
| Filia Kielce | 1 | Róża Jasnoch | student | 38 | 1 |
| Filia Kielce | 2 | Sonia Wlazły | pracownik | 21 | 1 |
| Filia Kielce | 3 | Liwia Rychel | pracownik | 19 | 1 |
| Filia Medyczna | 1 | Olga Guźniczak | zewnetrzny | 26 | 1 |
| Filia Medyczna | 2 | Jeremi Koćwin | student | 21 | 1 |
| Filia Medyczna | 3 | Dominik Małocha | student | 18 | 1 |

_… pokazano 12 z 27 wierszy_

## terminowosc_wg_typu

Terminowość zwrotów wg typu czytelnika – % spóźnień, mediana i 90. percentyl dni opóźnienia

| typ | zwrotow | spoznionych_proc | mediana_dni_opoznienia | p90_dni_opoznienia | sredni_czas_wypozyczenia_dni |
|---|---|---|---|---|---|
| zewnetrzny | 678 | 16.50 | 7 | 20.90 | 14.80 |
| student | 3108 | 14.60 | 8 | 23 | 20 |
| doktorant | 559 | 14.10 | 10 | 26 | 36.50 |
| pracownik | 793 | 13.10 | 7 | 22.70 | 53.20 |
