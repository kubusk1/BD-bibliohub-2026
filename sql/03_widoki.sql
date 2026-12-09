-- =====================================================================
-- BiblioHub – widoki
-- =====================================================================

-- Czytelnicy z zaległymi zwrotami (przetrzymane egzemplarze)
CREATE OR REPLACE VIEW v_zalegle_zwroty AS
SELECT r.rezerwacja_id,
       c.czytelnik_id,
       c.imie || ' ' || c.nazwisko             AS czytelnik,
       c.email,
       c.typ                                   AS typ_czytelnika,
       p.publikacja_id,
       p.tytul,
       e.numer_inwentarzowy,
       f.nazwa                                 AS filia,
       r.data_od,
       r.data_do,
       CURRENT_DATE - r.data_do                AS dni_po_terminie,
       round((CURRENT_DATE - r.data_do) * 0.50, 2) AS naliczana_kara
FROM rezerwacje r
JOIN czytelnicy  c ON c.czytelnik_id  = r.czytelnik_id
JOIN egzemplarze e ON e.egzemplarz_id = r.egzemplarz_id
JOIN publikacje  p ON p.publikacja_id = e.publikacja_id
JOIN filie       f ON f.filia_id      = e.filia_id
WHERE r.status = 'wypozyczona'
  AND r.data_do < CURRENT_DATE;

-- Saldo kar czytelnika: naliczone kary minus wpłaty na kary
CREATE OR REPLACE VIEW v_saldo_czytelnikow AS
SELECT c.czytelnik_id,
       c.imie || ' ' || c.nazwisko                    AS czytelnik,
       coalesce(k.suma_kar, 0)                        AS suma_kar,
       coalesce(w.suma_wplat, 0)                      AS suma_wplat,
       coalesce(k.suma_kar, 0) - coalesce(w.suma_wplat, 0) AS do_zaplaty
FROM czytelnicy c
LEFT JOIN (SELECT czytelnik_id, sum(kwota) AS suma_kar
           FROM kary GROUP BY czytelnik_id) k ON k.czytelnik_id = c.czytelnik_id
LEFT JOIN (SELECT czytelnik_id, sum(kwota) AS suma_wplat
           FROM platnosci WHERE kara_id IS NOT NULL GROUP BY czytelnik_id) w ON w.czytelnik_id = c.czytelnik_id;

-- Dostępność publikacji w filiach "na dziś"
CREATE OR REPLACE VIEW v_dostepnosc_publikacji AS
SELECT p.publikacja_id,
       p.tytul,
       f.filia_id,
       f.nazwa AS filia,
       count(*) FILTER (WHERE e.status <> 'wycofany') AS egzemplarzy,
       count(*) FILTER (WHERE e.status = 'dostepny'
                        AND NOT EXISTS (SELECT 1 FROM rezerwacje r
                                        WHERE r.egzemplarz_id = e.egzemplarz_id
                                          AND r.status = 'zarezerwowana'
                                          AND CURRENT_DATE BETWEEN r.data_od AND r.data_do)) AS dostepnych_teraz
FROM publikacje p
JOIN egzemplarze e ON e.publikacja_id = p.publikacja_id
JOIN filie f       ON f.filia_id      = e.filia_id
GROUP BY p.publikacja_id, p.tytul, f.filia_id, f.nazwa;

-- Zdarzenia outbox, których nie udało się przenieść (monitoring synchronizacji)
CREATE OR REPLACE VIEW v_outbox_problemy AS
SELECT outbox_id, typ_zdarzenia, agregat, agregat_id, proby, nastepna_proba,
       ostatni_blad, utworzono, now() - utworzono AS opoznienie
FROM outbox
WHERE przetworzono IS NULL AND proby > 0
ORDER BY outbox_id;
