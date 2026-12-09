# Wyniki zapytań – PostgreSQL

_Wygenerowano: 2026-12-10 00:40_

## przychod_miesieczny

Przychód miesięczny (kary i kaucje) z sumą narastającą w roku, zmianą m/m i średnią kroczącą 3 mies. (funkcje okna)

| miesiac | liczba_platnosci | z_kar | z_kaucji | razem | narastajaco_w_roku | zmiana_mm_proc | srednia_3m |
|---|---|---|---|---|---|---|---|
| 2025-12 | 69 | 382.44 | 1350 | 1732.44 | 1732.44 | – | 1732.44 |
| 2026-01 | 66 | 205.26 | 1290 | 1495.26 | 1495.26 | -13.70 | 1613.85 |
| 2026-02 | 59 | 640.28 | 870 | 1510.28 | 3005.54 | 1 | 1579.33 |
| 2026-03 | 75 | 339.76 | 1500 | 1839.76 | 4845.30 | 21.80 | 1615.10 |
| 2026-04 | 58 | 389.38 | 1020 | 1409.38 | 6254.68 | -23.40 | 1586.47 |
| 2026-05 | 67 | 205.96 | 1320 | 1525.96 | 7780.64 | 8.30 | 1591.70 |
| 2026-06 | 44 | 225.07 | 900 | 1125.07 | 8905.71 | -26.30 | 1353.47 |
| 2026-07 | 39 | 367.50 | 570 | 937.50 | 9843.21 | -16.70 | 1196.18 |
| 2026-08 | 41 | 183.52 | 630 | 813.52 | 10656.73 | -13.20 | 958.70 |
| 2026-09 | 57 | 427.52 | 1020 | 1447.52 | 12104.25 | 77.90 | 1066.18 |
| 2026-10 | 43 | 191.04 | 690 | 881.04 | 12985.29 | -39.10 | 1047.36 |
| 2026-11 | 61 | 246.55 | 1050 | 1296.55 | 14281.84 | 47.20 | 1208.37 |

_… pokazano 12 z 14 wierszy_

## najczesciej_wypozyczane

TOP 5 najczęściej wypożyczanych publikacji w każdym typie (ostatnie 12 mies.), ranking DENSE_RANK i udział w typie

| typ | miejsce | tytul | wypozyczen | czytelnikow | udzial_w_typie_proc |
|---|---|---|---|---|---|
| czasopismo | 1 | Dzieje i Źródła – rocznik 2020 | 92 | 42 | 13.26 |
| czasopismo | 2 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | 48 | 31 | 6.92 |
| czasopismo | 3 | Studia Matematyczne Południa – rocznik 2019 | 34 | 22 | 4.90 |
| czasopismo | 4 | Zdrowie i Społeczeństwo – rocznik 2025 | 33 | 22 | 4.76 |
| czasopismo | 5 | Logos i Etos – rocznik 2023 | 31 | 17 | 4.47 |
| czasopismo | 5 | Psychologia w Badaniach – rocznik 2022 | 31 | 24 | 4.47 |
| czasopismo | 5 | Rocznik Ekologiczny – rocznik 2018 | 31 | 21 | 4.47 |
| ksiazka | 1 | Psychometria. Ćwiczenia i zadania | 100 | 63 | 4.50 |
| ksiazka | 2 | Rynki kapitałowe w praktyce | 87 | 51 | 3.92 |
| ksiazka | 3 | Teoria literatury. Kompendium wiedzy | 86 | 52 | 3.87 |
| ksiazka | 4 | Leksykon: inżynieria oprogramowania | 62 | 39 | 2.79 |
| ksiazka | 5 | Etyka w praktyce | 60 | 25 | 2.70 |

## wykorzystanie_egzemplarzy

Wykorzystanie egzemplarzy w poprzednim pełnym miesiącu – % dni wypożyczenia, ranking w filii i średnia filii (OVER)

| filia | miejsce_w_filii | tytul | egzemplarz_id | dni_wypozyczenia | dni_w_miesiacu | wykorzystanie_proc | srednia_filii_proc |
|---|---|---|---|---|---|---|---|
| Biblioteka Główna | 1 | Współczesne kierunki: prawo administracyjne | 8 | 30 | 30 | 100 | 41.20 |
| Biblioteka Główna | 1 | Acta Physica Cracoviensia Fictiva – rocznik 2015 | 10 | 30 | 30 | 100 | 41.20 |
| Biblioteka Główna | 1 | Chemia organiczna. Ćwiczenia i zadania | 55 | 30 | 30 | 100 | 41.20 |
| Filia Katowice | 1 | Historia gospodarcza. Ćwiczenia i zadania | 539 | 30 | 30 | 100 | 12 |
| Filia Katowice | 1 | Statystyka matematyczna. Ćwiczenia i zadania | 711 | 30 | 30 | 100 | 12 |
| Filia Katowice | 3 | Rynki kapitałowe w praktyce | 307 | 20 | 30 | 66.70 | 12 |
| Filia Kielce | 1 | Astrofizyka. Kompendium wiedzy | 90 | 30 | 30 | 100 | 39.20 |
| Filia Kielce | 1 | Bazy danych. Kompendium wiedzy | 102 | 30 | 30 | 100 | 39.20 |
| Filia Kielce | 1 | Elektrodynamika. Ćwiczenia i zadania | 190 | 30 | 30 | 100 | 39.20 |
| Filia Medyczna | 1 | Zarys problematyki: biologia komórki | 31 | 30 | 30 | 100 | 44 |
| Filia Medyczna | 1 | Astrofizyka w praktyce | 144 | 30 | 30 | 100 | 44 |
| Filia Medyczna | 1 | Dzieje i Źródła – rocznik 2020 | 260 | 30 | 30 | 100 | 44 |

_… pokazano 12 z 27 wierszy_

## wykorzystanie_filii

Średnie wykorzystanie egzemplarzy w filiach (poprzedni miesiąc) i odsetek egzemplarzy nieużywanych

| filia | egzemplarzy | srednie_wykorzystanie_proc | nieuzywane_proc |
|---|---|---|---|
| Filia Medyczna | 81 | 44 | 37 |
| Biblioteka Główna | 210 | 41.20 | 34.30 |
| Filia Nowy Targ | 38 | 40.10 | 34.20 |
| Filia Kielce | 47 | 39.20 | 38.30 |
| Filia Nauk Ścisłych | 107 | 37.10 | 32.70 |
| Filia Oświęcim | 39 | 33.30 | 35.90 |
| Filia Tarnów | 81 | 30.80 | 49.40 |
| Filia Nowy Sącz | 70 | 30.20 | 51.40 |
| Filia Katowice | 67 | 12 | 62.70 |

## zalegle_zwroty

Czytelnicy z zaległymi zwrotami – liczba przetrzymanych pozycji, naliczana kara i ranking dłużników (RANK OVER)

| miejsce | czytelnik_id | czytelnik | typ_czytelnika | przetrzymanych | max_dni_po_terminie | naliczana_kara_razem | tytuly |
|---|---|---|---|---|---|---|---|
| 1 | 105 | Rozalia Straszak | student | 1 | 26 | 13 | Astrofizyka w praktyce |
| 2 | 178 | Marika Rycerz | student | 1 | 18 | 9 | Zarys problematyki: biologia komórki |
| 2 | 190 | Aurelia Bilik | doktorant | 1 | 18 | 9 | Psychometria. Ćwiczenia i zadania |
| 2 | 227 | Borys Goska | student | 2 | 13 | 9 | Ekologia w praktyce; Zarys problematyki: genetyka |
| 5 | 125 | Dominik Brojek | zewnetrzny | 1 | 6 | 3 | Teoria grafów. Podręcznik akademicki |
| 5 | 309 | Eliza Reich | student | 1 | 6 | 3 | Psychologia rozwojowa – teoria i zastosowania |
| 7 | 156 | Bruno Podsiedlik | student | 1 | 3 | 1.50 | Zdrowie i Społeczeństwo – rocznik 2020 |

## najaktywniejsi_czytelnicy_filii

3 najaktywniejszych czytelników w każdej filii (ROW_NUMBER) i kwartyl aktywności (NTILE)

| filia | nr | czytelnik | typ | wypozyczen | kwartyl |
|---|---|---|---|---|---|
| Biblioteka Główna | 1 | Rozalia Straszak | student | 54 | 1 |
| Biblioteka Główna | 2 | Dominik Małocha | student | 53 | 1 |
| Biblioteka Główna | 3 | Klara Kowaluk | zewnetrzny | 52 | 1 |
| Filia Katowice | 1 | Kornelia Potok | student | 31 | 1 |
| Filia Katowice | 2 | Natasza Kosiak | zewnetrzny | 30 | 1 |
| Filia Katowice | 3 | Rozalia Sapeta | student | 29 | 1 |
| Filia Kielce | 1 | Róża Jasnoch | student | 30 | 1 |
| Filia Kielce | 2 | Julita Nóżka | student | 20 | 1 |
| Filia Kielce | 3 | Sonia Wlazły | pracownik | 16 | 1 |
| Filia Medyczna | 1 | Klara Kowaluk | zewnetrzny | 21 | 1 |
| Filia Medyczna | 2 | Olga Guźniczak | zewnetrzny | 21 | 1 |
| Filia Medyczna | 3 | Rozalia Straszak | student | 21 | 1 |

_… pokazano 12 z 27 wierszy_

## terminowosc_wg_typu

Terminowość zwrotów wg typu czytelnika – % spóźnień, mediana i 90. percentyl dni opóźnienia

| typ | zwrotow | spoznionych_proc | mediana_dni_opoznienia | p90_dni_opoznienia | sredni_czas_wypozyczenia_dni |
|---|---|---|---|---|---|
| zewnetrzny | 790 | 16.70 | 7 | 21 | 15.10 |
| doktorant | 557 | 14.50 | 6 | 23 | 36.80 |
| pracownik | 757 | 14.40 | 7 | 21 | 53.50 |
| student | 3196 | 14.40 | 7 | 24 | 19.70 |
