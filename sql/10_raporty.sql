-- =====================================================================
-- BiblioHub – zapytania raportowe (PostgreSQL)
-- Każde zapytanie poprzedza linia "-- name: ..." – po niej wczytuje je
-- aplikacja (app/sql_raporty.py). Plik można też uruchomić w psql/pgAdmin.
-- =====================================================================

-- name: przychod_miesieczny
-- opis: Przychód miesięczny (kary i kaucje) z sumą narastającą w roku, zmianą m/m i średnią kroczącą 3 mies. (funkcje okna)
WITH miesiace AS (
    SELECT date_trunc('month', p.data_platnosci)::date                    AS miesiac,
           count(*)                                                        AS liczba_platnosci,
           coalesce(sum(p.kwota) FILTER (WHERE p.kara_id IS NOT NULL), 0)  AS z_kar,
           coalesce(sum(p.kwota) FILTER (WHERE p.wypozyczenie_id IS NOT NULL), 0) AS z_kaucji,
           sum(p.kwota)                                                    AS razem
    FROM platnosci p
    WHERE p.data_platnosci >= date_trunc('month', CURRENT_DATE) - interval '12 months'
    GROUP BY 1
)
SELECT to_char(miesiac, 'YYYY-MM')                                          AS miesiac,
       liczba_platnosci,
       z_kar,
       z_kaucji,
       razem,
       sum(razem) OVER (PARTITION BY date_trunc('year', miesiac) ORDER BY miesiac) AS narastajaco_w_roku,
       round(100.0 * (razem - lag(razem) OVER (ORDER BY miesiac))
             / nullif(lag(razem) OVER (ORDER BY miesiac), 0), 1)            AS zmiana_mm_proc,
       round(avg(razem) OVER (ORDER BY miesiac ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS srednia_3m
FROM miesiace
ORDER BY miesiac;

-- name: najczesciej_wypozyczane
-- opis: TOP 5 najczęściej wypożyczanych publikacji w każdym typie (ostatnie 12 mies.), ranking DENSE_RANK i udział w typie
WITH wyp AS (
    SELECT p.publikacja_id, p.tytul, p.typ,
           count(*)                       AS wypozyczen,
           count(DISTINCT r.czytelnik_id) AS czytelnikow
    FROM rezerwacje r
    JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
    JOIN publikacje  p ON p.publikacja_id = e.publikacja_id
    WHERE r.status IN ('wypozyczona', 'zwrocona')
      AND r.data_od >= CURRENT_DATE - interval '12 months'
    GROUP BY p.publikacja_id, p.tytul, p.typ
), ranking AS (
    SELECT *,
           DENSE_RANK() OVER (PARTITION BY typ ORDER BY wypozyczen DESC)                 AS miejsce,
           round(100.0 * wypozyczen / sum(wypozyczen) OVER (PARTITION BY typ), 2)        AS udzial_w_typie_proc
    FROM wyp
)
SELECT typ, miejsce, tytul, wypozyczen, czytelnikow, udzial_w_typie_proc
FROM ranking
WHERE miejsce <= 5
ORDER BY typ, miejsce, tytul;

-- name: wykorzystanie_egzemplarzy
-- opis: Wykorzystanie egzemplarzy w poprzednim pełnym miesiącu – % dni wypożyczenia, ranking w filii i średnia filii (OVER)
WITH m AS (
    SELECT date_trunc('month', CURRENT_DATE - interval '1 month')::date AS poczatek,
           date_trunc('month', CURRENT_DATE)::date                      AS koniec      -- przedział [poczatek, koniec)
), zajetosc AS (
    SELECT e.egzemplarz_id, e.filia_id, e.publikacja_id,
           m.koniec - m.poczatek AS dni_w_miesiacu,
           coalesce(sum(
               upper(daterange(r.data_od, coalesce(r.data_zwrotu, CURRENT_DATE), '[]') * daterange(m.poczatek, m.koniec))
             - lower(daterange(r.data_od, coalesce(r.data_zwrotu, CURRENT_DATE), '[]') * daterange(m.poczatek, m.koniec))
           ) FILTER (WHERE r.rezerwacja_id IS NOT NULL), 0) AS dni_wypozyczenia   -- bez FILTER: NULL z LEFT JOIN dałby zakres nieograniczony
    FROM m
    CROSS JOIN egzemplarze e
    LEFT JOIN rezerwacje r
           ON r.egzemplarz_id = e.egzemplarz_id
          AND r.status IN ('wypozyczona', 'zwrocona')
          AND r.data_od < m.koniec
          AND coalesce(r.data_zwrotu, CURRENT_DATE) >= m.poczatek
    WHERE e.data_nabycia < m.koniec
    GROUP BY e.egzemplarz_id, e.filia_id, e.publikacja_id, m.poczatek, m.koniec
), wynik AS (
    SELECT f.nazwa AS filia, p.tytul, z.egzemplarz_id, z.dni_wypozyczenia, z.dni_w_miesiacu,
           round(100.0 * z.dni_wypozyczenia / z.dni_w_miesiacu, 1)                               AS wykorzystanie_proc,
           round(avg(100.0 * z.dni_wypozyczenia / z.dni_w_miesiacu) OVER (PARTITION BY z.filia_id), 1) AS srednia_filii_proc,
           RANK() OVER (PARTITION BY z.filia_id ORDER BY z.dni_wypozyczenia DESC)                 AS miejsce_w_filii,
           ROW_NUMBER() OVER (PARTITION BY z.filia_id ORDER BY z.dni_wypozyczenia DESC, z.egzemplarz_id) AS nr
    FROM zajetosc z
    JOIN filie f      ON f.filia_id = z.filia_id
    JOIN publikacje p ON p.publikacja_id = z.publikacja_id
)
SELECT filia, miejsce_w_filii, tytul, egzemplarz_id, dni_wypozyczenia, dni_w_miesiacu,
       wykorzystanie_proc, srednia_filii_proc
FROM wynik
WHERE nr <= 3
ORDER BY filia, nr;

-- name: wykorzystanie_filii
-- opis: Średnie wykorzystanie egzemplarzy w filiach (poprzedni miesiąc) i odsetek egzemplarzy nieużywanych
WITH m AS (
    SELECT date_trunc('month', CURRENT_DATE - interval '1 month')::date AS poczatek,
           date_trunc('month', CURRENT_DATE)::date                      AS koniec
), zajetosc AS (
    SELECT e.egzemplarz_id, e.filia_id,
           m.koniec - m.poczatek AS dni_w_miesiacu,
           coalesce(sum(
               upper(daterange(r.data_od, coalesce(r.data_zwrotu, CURRENT_DATE), '[]') * daterange(m.poczatek, m.koniec))
             - lower(daterange(r.data_od, coalesce(r.data_zwrotu, CURRENT_DATE), '[]') * daterange(m.poczatek, m.koniec))
           ) FILTER (WHERE r.rezerwacja_id IS NOT NULL), 0) AS dni_wypozyczenia   -- bez FILTER: NULL z LEFT JOIN dałby zakres nieograniczony
    FROM m
    CROSS JOIN egzemplarze e
    LEFT JOIN rezerwacje r
           ON r.egzemplarz_id = e.egzemplarz_id
          AND r.status IN ('wypozyczona', 'zwrocona')
          AND r.data_od < m.koniec
          AND coalesce(r.data_zwrotu, CURRENT_DATE) >= m.poczatek
    WHERE e.data_nabycia < m.koniec
    GROUP BY e.egzemplarz_id, e.filia_id, m.poczatek, m.koniec
)
SELECT f.nazwa                                                         AS filia,
       count(*)                                                        AS egzemplarzy,
       round(avg(100.0 * dni_wypozyczenia / dni_w_miesiacu), 1)        AS srednie_wykorzystanie_proc,
       round(100.0 * count(*) FILTER (WHERE dni_wypozyczenia = 0) / count(*), 1) AS nieuzywane_proc
FROM zajetosc z JOIN filie f ON f.filia_id = z.filia_id
GROUP BY f.nazwa
ORDER BY srednie_wykorzystanie_proc DESC;

-- name: zalegle_zwroty
-- opis: Czytelnicy z zaległymi zwrotami – liczba przetrzymanych pozycji, naliczana kara i ranking dłużników (RANK OVER)
SELECT RANK() OVER (ORDER BY sum(naliczana_kara) DESC)        AS miejsce,
       czytelnik_id,
       czytelnik,
       typ_czytelnika,
       count(*)                                               AS przetrzymanych,
       max(dni_po_terminie)                                   AS max_dni_po_terminie,
       sum(naliczana_kara)                                    AS naliczana_kara_razem,
       string_agg(tytul, '; ' ORDER BY dni_po_terminie DESC)  AS tytuly
FROM v_zalegle_zwroty
GROUP BY czytelnik_id, czytelnik, typ_czytelnika
ORDER BY miejsce, czytelnik_id;

-- name: najaktywniejsi_czytelnicy_filii
-- opis: 3 najaktywniejszych czytelników w każdej filii (ROW_NUMBER) i kwartyl aktywności (NTILE)
WITH aktywnosc AS (
    SELECT e.filia_id, r.czytelnik_id, count(*) AS wypozyczen
    FROM rezerwacje r JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
    WHERE r.status IN ('wypozyczona', 'zwrocona')
    GROUP BY e.filia_id, r.czytelnik_id
), ranking AS (
    SELECT a.*,
           ROW_NUMBER() OVER (PARTITION BY a.filia_id ORDER BY a.wypozyczen DESC, a.czytelnik_id) AS nr,
           NTILE(4)     OVER (PARTITION BY a.filia_id ORDER BY a.wypozyczen DESC)                 AS kwartyl
    FROM aktywnosc a
)
SELECT f.nazwa AS filia, r.nr, c.imie || ' ' || c.nazwisko AS czytelnik, c.typ, r.wypozyczen, r.kwartyl
FROM ranking r
JOIN filie f      ON f.filia_id = r.filia_id
JOIN czytelnicy c ON c.czytelnik_id = r.czytelnik_id
WHERE r.nr <= 3
ORDER BY f.nazwa, r.nr;

-- name: terminowosc_wg_typu
-- opis: Terminowość zwrotów wg typu czytelnika – % spóźnień, mediana i 90. percentyl dni opóźnienia
SELECT c.typ,
       count(*)                                                              AS zwrotow,
       round(100.0 * count(*) FILTER (WHERE r.data_zwrotu > r.data_do) / count(*), 1) AS spoznionych_proc,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY greatest(r.data_zwrotu - r.data_do, 0))
           FILTER (WHERE r.data_zwrotu > r.data_do)                          AS mediana_dni_opoznienia,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY greatest(r.data_zwrotu - r.data_do, 0))
           FILTER (WHERE r.data_zwrotu > r.data_do)                          AS p90_dni_opoznienia,
       round(avg(r.data_zwrotu - r.data_od), 1)                              AS sredni_czas_wypozyczenia_dni
FROM rezerwacje r JOIN czytelnicy c ON c.czytelnik_id = r.czytelnik_id
WHERE r.status = 'zwrocona'
GROUP BY c.typ
ORDER BY spoznionych_proc DESC;
