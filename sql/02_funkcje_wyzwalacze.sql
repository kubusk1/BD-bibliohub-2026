-- =====================================================================
-- BiblioHub – funkcje, procedury i wyzwalacze
-- =====================================================================

-- Pomocnicza: czy trwa masowe ładowanie danych (generator)?
-- Generator ustawia: SET LOCAL bibliohub.bulk_load = 'on'
-- i zasila MongoDB/Neo4j bezpośrednio, więc outbox jest wtedy pomijany.
CREATE OR REPLACE FUNCTION fn_bulk_load() RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT coalesce(current_setting('bibliohub.bulk_load', true), 'off') = 'on'
$$;

-- ---------------------------------------------------------------------
-- WYZWALACZ 1: walidacja rezerwacji (reguły biznesowe zależne od
-- innych tabel, których nie da się wyrazić przez CHECK)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_rezerwacje_walidacja() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_typ        typy_czytelnikow%ROWTYPE;
    v_aktywny    boolean;
    v_status_egz text;
    v_aktywne    int;
BEGIN
    -- Sprawdzamy tylko rezerwacje aktywne (zarezerwowana / wypozyczona).
    IF NEW.status NOT IN ('zarezerwowana', 'wypozyczona') THEN
        RETURN NEW;
    END IF;

    -- Blokada wiersza czytelnika serializuje równoległe rezerwacje tej
    -- samej osoby (inaczej dwie transakcje mogłyby przekroczyć limit).
    SELECT t.*, c.aktywny INTO v_typ.typ, v_typ.max_dni, v_typ.max_wypozyczen, v_typ.kaucja_za_egz, v_aktywny
    FROM czytelnicy c JOIN typy_czytelnikow t ON t.typ = c.typ
    WHERE c.czytelnik_id = NEW.czytelnik_id
    FOR UPDATE OF c;

    IF NOT v_aktywny THEN
        RAISE EXCEPTION 'Czytelnik % ma zablokowane konto', NEW.czytelnik_id
            USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.data_do - NEW.data_od > v_typ.max_dni THEN
        RAISE EXCEPTION 'Okres % dni przekracza limit % dni dla typu "%"',
            NEW.data_do - NEW.data_od, v_typ.max_dni, v_typ.typ
            USING ERRCODE = 'check_violation';
    END IF;

    SELECT status INTO v_status_egz FROM egzemplarze WHERE egzemplarz_id = NEW.egzemplarz_id;
    IF v_status_egz = 'wycofany' THEN
        RAISE EXCEPTION 'Egzemplarz % jest wycofany z obiegu', NEW.egzemplarz_id
            USING ERRCODE = 'check_violation';
    END IF;

    -- Limit jednoczesnych rezerwacji/wypożyczeń (tylko gdy rezerwacja
    -- dopiero staje się aktywna).
    IF TG_OP = 'INSERT' OR OLD.status NOT IN ('zarezerwowana', 'wypozyczona') THEN
        SELECT count(*) INTO v_aktywne
        FROM rezerwacje
        WHERE czytelnik_id = NEW.czytelnik_id
          AND status IN ('zarezerwowana', 'wypozyczona');
        IF v_aktywne >= v_typ.max_wypozyczen THEN
            RAISE EXCEPTION 'Czytelnik % osiągnął limit % aktywnych pozycji',
                NEW.czytelnik_id, v_typ.max_wypozyczen
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;

    RETURN NEW;
END $$;

CREATE TRIGGER trg_rezerwacje_walidacja
    BEFORE INSERT OR UPDATE ON rezerwacje
    FOR EACH ROW EXECUTE FUNCTION fn_rezerwacje_walidacja();

-- ---------------------------------------------------------------------
-- WYZWALACZ 2: po zmianie statusu rezerwacji
--  a) aktualizuje status egzemplarza,
--  b) dopisuje zdarzenie do outbox (synchronizacja z MongoDB i Neo4j).
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_rezerwacje_po_zmianie() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_zdarzenie text;
    v_pub_id    int;
    v_filia_id  int;
BEGIN
    -- a) status egzemplarza
    IF NEW.status = 'wypozyczona' AND (TG_OP = 'INSERT' OR OLD.status <> 'wypozyczona') THEN
        UPDATE egzemplarze SET status = 'wypozyczony'
        WHERE egzemplarz_id = NEW.egzemplarz_id AND status <> 'wycofany';
    ELSIF TG_OP = 'UPDATE' AND OLD.status = 'wypozyczona'
          AND NEW.status IN ('zwrocona', 'anulowana') THEN
        UPDATE egzemplarze SET status = 'dostepny'
        WHERE egzemplarz_id = NEW.egzemplarz_id AND status = 'wypozyczony';
    END IF;

    -- b) outbox
    IF fn_bulk_load() THEN
        RETURN NULL;
    END IF;

    v_zdarzenie := CASE
        WHEN TG_OP = 'INSERT' AND NEW.status = 'zarezerwowana' THEN 'REZERWACJA_UTWORZONA'
        WHEN NEW.status = 'wypozyczona' AND (TG_OP = 'INSERT' OR OLD.status <> 'wypozyczona') THEN 'WYPOZYCZENIE'
        WHEN NEW.status = 'zwrocona'    AND (TG_OP = 'INSERT' OR OLD.status <> 'zwrocona')    THEN 'ZWROT'
        WHEN NEW.status = 'anulowana'   AND (TG_OP = 'INSERT' OR OLD.status <> 'anulowana')   THEN 'ANULOWANIE'
    END;

    IF v_zdarzenie IS NOT NULL THEN
        SELECT publikacja_id, filia_id INTO v_pub_id, v_filia_id
        FROM egzemplarze WHERE egzemplarz_id = NEW.egzemplarz_id;

        INSERT INTO outbox (typ_zdarzenia, agregat, agregat_id, payload)
        VALUES (v_zdarzenie, 'rezerwacja', NEW.rezerwacja_id,
                jsonb_build_object(
                    'rezerwacja_id', NEW.rezerwacja_id,
                    'czytelnik_id',  NEW.czytelnik_id,
                    'egzemplarz_id', NEW.egzemplarz_id,
                    'publikacja_id', v_pub_id,
                    'filia_id',      v_filia_id,
                    'data_od',       NEW.data_od,
                    'data_do',       NEW.data_do,
                    'data_zwrotu',   NEW.data_zwrotu,
                    'status',        NEW.status));
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER trg_rezerwacje_po_zmianie
    AFTER INSERT OR UPDATE OF status ON rezerwacje
    FOR EACH ROW EXECUTE FUNCTION fn_rezerwacje_po_zmianie();

-- ---------------------------------------------------------------------
-- WYZWALACZ 3: fizyczne egzemplarze mają tylko książki i czasopisma
-- (artykuły i e-booki są dostępne online).
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_egzemplarze_typ_publikacji() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_typ text;
BEGIN
    SELECT typ INTO v_typ FROM publikacje WHERE publikacja_id = NEW.publikacja_id;
    IF v_typ NOT IN ('ksiazka', 'czasopismo') THEN
        RAISE EXCEPTION 'Publikacja % jest typu "%" – nie ma egzemplarzy fizycznych',
            NEW.publikacja_id, v_typ USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_egzemplarze_typ_publikacji
    BEFORE INSERT OR UPDATE OF publikacja_id ON egzemplarze
    FOR EACH ROW EXECUTE FUNCTION fn_egzemplarze_typ_publikacji();

-- ---------------------------------------------------------------------
-- WYZWALACZ 4 (ogólny): zapis encji do outbox
-- argumenty: (typ_zdarzenia, kolumna_z_id_agregatu)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_outbox_encja() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_row jsonb := to_jsonb(NEW);
BEGIN
    IF fn_bulk_load() THEN
        RETURN NULL;
    END IF;
    INSERT INTO outbox (typ_zdarzenia, agregat, agregat_id, payload)
    VALUES (TG_ARGV[0], TG_TABLE_NAME, (v_row ->> TG_ARGV[1])::bigint, v_row);
    RETURN NULL;
END $$;

CREATE TRIGGER trg_czytelnicy_outbox
    AFTER INSERT OR UPDATE ON czytelnicy
    FOR EACH ROW EXECUTE FUNCTION fn_outbox_encja('CZYTELNIK_ZAPISANY', 'czytelnik_id');

CREATE TRIGGER trg_adresy_outbox
    AFTER INSERT OR UPDATE ON adresy
    FOR EACH ROW EXECUTE FUNCTION fn_outbox_encja('ADRES_ZAPISANY', 'czytelnik_id');

CREATE TRIGGER trg_publikacje_outbox
    AFTER INSERT OR UPDATE ON publikacje
    FOR EACH ROW EXECUTE FUNCTION fn_outbox_encja('PUBLIKACJA_ZAPISANA', 'publikacja_id');

-- egzemplarze: tylko zmiany wpływające na zasób filii (nowy egzemplarz,
-- przeniesienie do innej filii, wycofanie) – nie każde wypożyczenie.
CREATE TRIGGER trg_egzemplarze_outbox_ins
    AFTER INSERT ON egzemplarze
    FOR EACH ROW EXECUTE FUNCTION fn_outbox_encja('ZASOB_FILII_ZMIENIONY', 'egzemplarz_id');

CREATE TRIGGER trg_egzemplarze_outbox_upd
    AFTER UPDATE ON egzemplarze
    FOR EACH ROW
    WHEN (OLD.filia_id IS DISTINCT FROM NEW.filia_id
          OR (OLD.status = 'wycofany') IS DISTINCT FROM (NEW.status = 'wycofany'))
    EXECUTE FUNCTION fn_outbox_encja('ZASOB_FILII_ZMIENIONY', 'egzemplarz_id');

-- ---------------------------------------------------------------------
-- FUNKCJA: wolne egzemplarze publikacji w terminie
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_dostepne_egzemplarze(
    p_publikacja_id INT,
    p_od            DATE,
    p_do            DATE,
    p_filie         INT[] DEFAULT NULL)
RETURNS TABLE (egzemplarz_id INT, filia_id INT, numer_inwentarzowy VARCHAR, stan_techniczny VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT e.egzemplarz_id, e.filia_id, e.numer_inwentarzowy, e.stan_techniczny
    FROM egzemplarze e
    WHERE e.publikacja_id = p_publikacja_id
      AND e.status <> 'wycofany'
      AND (p_filie IS NULL OR e.filia_id = ANY (p_filie))
      AND NOT EXISTS (
            SELECT 1 FROM rezerwacje r
            WHERE r.egzemplarz_id = e.egzemplarz_id
              AND r.status IN ('zarezerwowana', 'wypozyczona')
              AND (daterange(r.data_od, r.data_do, '[]') && daterange(p_od, p_do, '[]')
                   -- przetrzymany egzemplarz jest niedostępny, dopóki nie wróci
                   OR (r.status = 'wypozyczona' AND r.data_do < CURRENT_DATE)))
    ORDER BY e.filia_id, e.egzemplarz_id
$$;

-- ---------------------------------------------------------------------
-- FUNKCJA: rezerwacja dowolnego wolnego egzemplarza publikacji.
-- Jeśli równoległa transakcja zajmie ten sam egzemplarz, EXCLUDE zgłosi
-- exclusion_violation – łapiemy go i próbujemy kolejny egzemplarz.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_zarezerwuj(
    p_czytelnik_id  INT,
    p_publikacja_id INT,
    p_od            DATE,
    p_do            DATE,
    p_filia_id      INT DEFAULT NULL)
RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    v_egz    INT;
    v_rez_id BIGINT;
BEGIN
    IF p_od < CURRENT_DATE THEN
        RAISE EXCEPTION 'Nie można rezerwować wstecz (%)', p_od USING ERRCODE = 'check_violation';
    END IF;

    FOR v_egz IN
        SELECT d.egzemplarz_id
        FROM fn_dostepne_egzemplarze(p_publikacja_id, p_od, p_do,
                                     CASE WHEN p_filia_id IS NULL THEN NULL ELSE ARRAY[p_filia_id] END) d
    LOOP
        BEGIN
            INSERT INTO rezerwacje (egzemplarz_id, czytelnik_id, data_od, data_do, status)
            VALUES (v_egz, p_czytelnik_id, p_od, p_do, 'zarezerwowana')
            RETURNING rezerwacja_id INTO v_rez_id;
            RETURN v_rez_id;
        EXCEPTION WHEN exclusion_violation THEN
            CONTINUE;   -- ktoś nas uprzedził – próbujemy następny egzemplarz
        END;
    END LOOP;

    RAISE EXCEPTION 'Brak wolnych egzemplarzy publikacji % w terminie % – %',
        p_publikacja_id, p_od, p_do USING ERRCODE = 'no_data_found';
END $$;

-- ---------------------------------------------------------------------
-- PROCEDURA (funkcja) TRANSAKCYJNA: wypożyczenie kilku egzemplarzy.
-- Wypożyczenie (nagłówek) + pozycje + rezerwacje + płatność kaucji +
-- zmiana statusu egzemplarzy (wyzwalacz). Każdy błąd -> ROLLBACK całości.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_wypozycz(
    p_czytelnik_id INT,
    p_filia_id     INT,
    p_egzemplarze  INT[],
    p_dni          INT  DEFAULT NULL,
    p_metoda       TEXT DEFAULT 'karta',
    p_data         DATE DEFAULT CURRENT_DATE)
RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    v_typ     typy_czytelnikow%ROWTYPE;
    v_wyp_id  BIGINT;
    v_egz     egzemplarze%ROWTYPE;
    v_rez_id  BIGINT;
    v_dni     INT;
    v_kaucja  NUMERIC(10,2) := 0;
    e         INT;
BEGIN
    IF p_egzemplarze IS NULL OR cardinality(p_egzemplarze) = 0 THEN
        RAISE EXCEPTION 'Nie podano egzemplarzy' USING ERRCODE = 'invalid_parameter_value';
    END IF;

    SELECT t.* INTO v_typ
    FROM czytelnicy c JOIN typy_czytelnikow t ON t.typ = c.typ
    WHERE c.czytelnik_id = p_czytelnik_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Czytelnik % nie istnieje', p_czytelnik_id USING ERRCODE = 'foreign_key_violation';
    END IF;
    v_dni := coalesce(p_dni, v_typ.max_dni);

    INSERT INTO wypozyczenia (czytelnik_id, filia_id, data_wypozyczenia)
    VALUES (p_czytelnik_id, p_filia_id,
            CASE WHEN p_data = CURRENT_DATE THEN now() ELSE p_data + time '12:00' END)
    RETURNING wypozyczenie_id INTO v_wyp_id;

    FOREACH e IN ARRAY p_egzemplarze LOOP
        SELECT * INTO v_egz FROM egzemplarze WHERE egzemplarz_id = e FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Egzemplarz % nie istnieje', e USING ERRCODE = 'foreign_key_violation';
        END IF;
        IF v_egz.filia_id <> p_filia_id THEN
            RAISE EXCEPTION 'Egzemplarz % znajduje się w innej filii (%)', e, v_egz.filia_id
                USING ERRCODE = 'check_violation';
        END IF;
        IF v_egz.status <> 'dostepny' THEN
            RAISE EXCEPTION 'Egzemplarz % ma status "%"', e, v_egz.status USING ERRCODE = 'check_violation';
        END IF;

        -- Jeśli czytelnik ma rezerwację tego egzemplarza na dziś – realizujemy ją.
        UPDATE rezerwacje
        SET status = 'wypozyczona', data_od = p_data, data_do = p_data + v_dni
        WHERE rezerwacja_id = (
            SELECT rezerwacja_id FROM rezerwacje
            WHERE egzemplarz_id = e AND czytelnik_id = p_czytelnik_id
              AND status = 'zarezerwowana' AND p_data BETWEEN data_od AND data_do
            ORDER BY data_od LIMIT 1)
        RETURNING rezerwacja_id INTO v_rez_id;

        IF v_rez_id IS NULL THEN
            -- EXCLUDE odrzuci wstawienie, jeśli termin koliduje z cudzą rezerwacją
            INSERT INTO rezerwacje (egzemplarz_id, czytelnik_id, data_od, data_do, status)
            VALUES (e, p_czytelnik_id, p_data, p_data + v_dni, 'wypozyczona')
            RETURNING rezerwacja_id INTO v_rez_id;
        END IF;

        INSERT INTO pozycje_wypozyczen (wypozyczenie_id, czytelnik_id, rezerwacja_id, kaucja)
        VALUES (v_wyp_id, p_czytelnik_id, v_rez_id, v_typ.kaucja_za_egz);

        v_kaucja := v_kaucja + v_typ.kaucja_za_egz;
        v_rez_id := NULL;
    END LOOP;

    IF v_kaucja > 0 THEN
        INSERT INTO platnosci (czytelnik_id, wypozyczenie_id, kwota, metoda, data_platnosci)
        VALUES (p_czytelnik_id, v_wyp_id, v_kaucja, p_metoda,
                CASE WHEN p_data = CURRENT_DATE THEN now() ELSE p_data + time '12:00' END);
    END IF;

    RETURN v_wyp_id;
END $$;

-- ---------------------------------------------------------------------
-- PROCEDURA (funkcja) TRANSAKCYJNA: zwrot egzemplarza z rozliczeniem.
-- Zwrot + kary (przetrzymanie / uszkodzenie / zagubienie) + opcjonalna
-- płatność + zmiana stanu egzemplarza. Zwraca łączną kwotę kar.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_zwroc(
    p_rezerwacja_id BIGINT,
    p_stan          TEXT    DEFAULT NULL,   -- nowy stan techniczny (np. 'uszkodzony')
    p_zagubiony     BOOLEAN DEFAULT FALSE,
    p_metoda        TEXT    DEFAULT NULL,   -- jeśli podana: kary opłacone od razu
    p_data          DATE    DEFAULT CURRENT_DATE)
RETURNS NUMERIC
LANGUAGE plpgsql AS $$
DECLARE
    c_stawka_dzienna CONSTANT NUMERIC := 0.50;   -- zł za dzień przetrzymania
    c_proc_uszkodz   CONSTANT NUMERIC := 0.30;   -- 30% wartości za uszkodzenie
    v_rez     rezerwacje%ROWTYPE;
    v_wartosc NUMERIC;
    v_dni     INT;
    v_suma    NUMERIC := 0;
BEGIN
    SELECT r.* INTO v_rez FROM rezerwacje r WHERE r.rezerwacja_id = p_rezerwacja_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Rezerwacja % nie istnieje', p_rezerwacja_id USING ERRCODE = 'no_data_found';
    END IF;
    IF v_rez.status <> 'wypozyczona' THEN
        RAISE EXCEPTION 'Rezerwacja % ma status "%" – nie można jej zwrócić', p_rezerwacja_id, v_rez.status
            USING ERRCODE = 'check_violation';
    END IF;

    SELECT p.wartosc INTO v_wartosc
    FROM egzemplarze e JOIN publikacje p USING (publikacja_id)
    WHERE e.egzemplarz_id = v_rez.egzemplarz_id;

    UPDATE rezerwacje SET status = 'zwrocona', data_zwrotu = p_data
    WHERE rezerwacja_id = p_rezerwacja_id;

    v_dni := p_data - v_rez.data_do;
    IF v_dni > 0 THEN
        INSERT INTO kary (rezerwacja_id, czytelnik_id, powod, kwota, data_naliczenia)
        VALUES (p_rezerwacja_id, v_rez.czytelnik_id, 'przetrzymanie', round(v_dni * c_stawka_dzienna, 2), p_data);
        v_suma := v_suma + round(v_dni * c_stawka_dzienna, 2);
    END IF;

    IF p_zagubiony THEN
        INSERT INTO kary (rezerwacja_id, czytelnik_id, powod, kwota, data_naliczenia)
        VALUES (p_rezerwacja_id, v_rez.czytelnik_id, 'zagubienie', v_wartosc, p_data);
        v_suma := v_suma + v_wartosc;
        UPDATE egzemplarze SET status = 'wycofany' WHERE egzemplarz_id = v_rez.egzemplarz_id;
    ELSIF p_stan IS NOT NULL THEN
        UPDATE egzemplarze SET stan_techniczny = p_stan WHERE egzemplarz_id = v_rez.egzemplarz_id;
        IF p_stan = 'uszkodzony' THEN
            INSERT INTO kary (rezerwacja_id, czytelnik_id, powod, kwota, data_naliczenia)
            VALUES (p_rezerwacja_id, v_rez.czytelnik_id, 'uszkodzenie', round(v_wartosc * c_proc_uszkodz, 2), p_data);
            v_suma := v_suma + round(v_wartosc * c_proc_uszkodz, 2);
        END IF;
    END IF;

    IF p_metoda IS NOT NULL AND v_suma > 0 THEN
        INSERT INTO platnosci (czytelnik_id, kara_id, kwota, metoda, data_platnosci)
        SELECT k.czytelnik_id, k.kara_id, k.kwota, p_metoda,
               CASE WHEN p_data = CURRENT_DATE THEN now() ELSE p_data + time '12:00' END
        FROM kary k WHERE k.rezerwacja_id = p_rezerwacja_id;
    END IF;

    RETURN v_suma;
END $$;
