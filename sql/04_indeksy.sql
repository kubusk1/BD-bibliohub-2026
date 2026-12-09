-- =====================================================================
-- BiblioHub – indeksy
-- Uzasadnienie planami wykonania: scripts/explain_indeksy.py
-- (wyniki w docs/wyniki/explain.md)
-- =====================================================================

-- [E1] Historia wypożyczeń czytelnika (profil) + liczenie aktywnych
--      rezerwacji w wyzwalaczu walidującym.
CREATE INDEX IF NOT EXISTS ix_rezerwacje_czytelnik_data
    ON rezerwacje (czytelnik_id, data_od DESC);

-- [E2] Zaległe zwroty: indeks częściowy – tylko bieżące wypożyczenia
--      (kilka % wierszy), posortowane po terminie zwrotu.
CREATE INDEX IF NOT EXISTS ix_rezerwacje_wypozyczone_termin
    ON rezerwacje (data_do)
    WHERE status = 'wypozyczona';

-- [E3] Raport przychodu miesięcznego – zakres dat płatności.
CREATE INDEX IF NOT EXISTS ix_platnosci_data
    ON platnosci (data_platnosci);

-- Klucze obce, po których łączymy (PostgreSQL nie tworzy ich automatycznie)
CREATE INDEX IF NOT EXISTS ix_egzemplarze_publikacja ON egzemplarze (publikacja_id);
CREATE INDEX IF NOT EXISTS ix_egzemplarze_filia      ON egzemplarze (filia_id);
CREATE INDEX IF NOT EXISTS ix_pozycje_wypozyczenie   ON pozycje_wypozyczen (wypozyczenie_id);
CREATE INDEX IF NOT EXISTS ix_platnosci_kara         ON platnosci (kara_id) WHERE kara_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_platnosci_wypozyczenie ON platnosci (wypozyczenie_id) WHERE wypozyczenie_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_kary_czytelnik         ON kary (czytelnik_id);
CREATE INDEX IF NOT EXISTS ix_filie_miasto           ON filie (miasto_id);

-- Kolejka outbox: tylko nieprzetworzone zdarzenia
CREATE INDEX IF NOT EXISTS ix_outbox_do_przetworzenia
    ON outbox (outbox_id)
    WHERE przetworzono IS NULL;
