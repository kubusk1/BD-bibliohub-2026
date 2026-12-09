# BiblioHub – biblioteka akademicka na trzech bazach danych

**Projekt zaliczeniowy: „Jeden system, trzy bazy danych – SQL, MongoDB i Neo4j”**

**Temat:** Biblioteka akademicka (temat alternatywny z listy)

**Zespół:** Dawid Knapczyk · Jakub Kiljański · Henryk Baran

**Repozytorium:** https://github.com/kubusk1/BD-bibliohub-2026.git

**Data:** 8.12.2026

## 1. Cel i podział danych między bazy

BiblioHub obsługuje sieć bibliotek uczelnianych: dziewięć filii w kilku miastach, czytelników różnych typów
(student, doktorant, pracownik, czytelnik zewnętrzny) i cztery rodzaje publikacji: książki, artykuły,
e-booki i czasopisma. Czytelnik przegląda katalog, rezerwuje egzemplarz na wybrane dni, wypożycza go
i zwraca (czasem z karą), wystawia recenzje i dostaje rekomendacje lektur.

Dane rozdzieliliśmy tak, żeby każda baza przechowywała to, do czego najlepiej pasuje jej model
(polyglot persistence). Baza relacyjna jest jedynym **źródłem prawdy o pieniądzach i dostępności
egzemplarzy**; MongoDB i Neo4j dostają kopię zmian po zatwierdzeniu transakcji.

| Baza | Odpowiada za | Dlaczego ta baza |
|---|---|---|
| PostgreSQL 16 | czytelnicy, adresy, filie, miasta, publikacje (id, tytuł, typ, wartość), egzemplarze, rezerwacje, wypożyczenia i ich pozycje, kary, płatności, outbox | transakcje ACID i ograniczenia integralności: ten sam egzemplarz nie może być zarezerwowany ani wypożyczony dwa razy w nakładającym się terminie; kary i płatności muszą się zgadzać co do grosza |
| MongoDB 7 | pełny opis publikacji (autorzy, parametry zależne od typu, spis treści, formaty, numery czasopisma, zdjęcia), recenzje, dziennik zdarzeń (wyświetlenia, wyszukiwania, koszyk) | książka ma ISBN i oprawę, artykuł DOI i czasopismo, e-book formaty i DRM, czasopismo ISSN i numery – elastyczny schemat dokumentów; duży wolumen zdarzeń, agregacje, wyszukiwanie pełnotekstowe, TTL |
| Neo4j 5 | sieć cytowań, współautorstwo, kto co wypożyczył/ocenił, dziedziny, zasoby filii, połączenia drogowe między miastami | rekomendacje („czytali też”), lektury powiązane cytowaniami do 2 kroków, podobieństwo czytelników, najkrótsza trasa do filii – zapytania po wielu poziomach relacji |

W porównaniu z tematem GearHub: *klient* → czytelnik, *produkt* → publikacja, *egzemplarz sprzętu* →
egzemplarz książki/czasopisma, *zamówienie* → wypożyczenie (nagłówek + pozycje), *płatność* → kaucja
albo kara, *PASUJE_DO* → CYTUJE, *KUPIL* → ZAREZERWOWAL, *Kategoria* → dziedzina nauki.

![Architektura systemu – aplikacja, trzy bazy i synchronizacja przez outbox](diagramy/architektura.png){szer=14}

<!-- nowa_strona -->

## 2. Model relacyjny (PostgreSQL)

![Diagram ERD bazy relacyjnej](diagramy/erd.png){szer=17}

**Normalizacja (3NF).** Każda tabela opisuje jeden byt, a atrybuty zależą wyłącznie od klucza.
Reguły wypożyczeń (limit dni, limit pozycji, kaucja) zależą od *typu* czytelnika, a nie od czytelnika,
więc są w osobnej tabeli `typy_czytelnikow`. Miasto jest osobną encją (używają jej adresy, filie
i graf). Opis publikacji, który nie wpływa na pieniądze ani dostępność, przenieśliśmy do MongoDB.
Rodzaj płatności (kaucja / kara) nie jest przechowywany – wynika z tego, który klucz obcy jest ustawiony.
Jedyną świadomą redundancją jest `egzemplarze.status`: utrzymuje go wyzwalacz, a przyspiesza on
sprawdzanie dostępności przy ladzie.

**Ograniczenia wynikające z reguł biznesowych:**

- `CHECK` na zakresach i słownikach: rok wydania, wartość > 0, status, stan techniczny, format numeru karty
  i kodu pocztowego, `data_do >= data_od`, `(status = 'zwrocona') = (data_zwrotu IS NOT NULL)`;
- `UNIQUE`: e-mail, numer karty, numer inwentarzowy, jeden adres danego rodzaju, jedna kara danego rodzaju na rezerwację;
- złożone klucze obce `(wypozyczenie_id, czytelnik_id)`, `(rezerwacja_id, czytelnik_id)`, `(kara_id, czytelnik_id)` –
  baza sama pilnuje, żeby pozycja wypożyczenia, rezerwacja, kara i płatność należały do tego samego czytelnika;
- `CHECK (num_nonnulls(wypozyczenie_id, kara_id) = 1)` – płatność dotyczy dokładnie jednego celu.

**Brak podwójnej rezerwacji – baza pilnuje tego sama.** Wypożyczenie jest rezerwacją w statusie
`wypozyczona`, więc jedno ograniczenie `EXCLUDE` obejmuje oba przypadki:

```sql
CONSTRAINT rezerwacje_bez_kolizji EXCLUDE USING gist (
    egzemplarz_id WITH =,
    daterange(data_od, data_do, '[]') WITH &&
) WHERE (status IN ('zarezerwowana', 'wypozyczona'))
```

Próba wstawienia nakładającego się terminu kończy się błędem `23P01 exclusion_violation`
(niezależnie od aplikacji, także przy równoległych transakcjach). Funkcja `fn_zarezerwuj` łapie ten
błąd i próbuje kolejny wolny egzemplarz.

**Procedury, wyzwalacze, widoki.**

| Obiekt | Rola |
|---|---|
| `fn_wypozycz(czytelnik, filia, egzemplarze[], dni, metoda)` | transakcja wypożyczenia: nagłówek, dla każdego egzemplarza blokada `FOR UPDATE`, realizacja własnej rezerwacji albo nowa rezerwacja, pozycja, kaucja i płatność |
| `fn_zwroc(rezerwacja, stan, zagubiony, metoda)` | zwrot: kary za przetrzymanie (0,50 zł/dzień), uszkodzenie (30% wartości), zagubienie (100%), płatność, stan egzemplarza |
| `fn_zarezerwuj`, `fn_dostepne_egzemplarze` | rezerwacja dowolnego wolnego egzemplarza; wolne egzemplarze w terminie |
| `trg_rezerwacje_walidacja` (BEFORE) | konto aktywne, limit dni i liczby pozycji dla typu czytelnika, egzemplarz niewycofany |
| `trg_rezerwacje_po_zmianie` (AFTER) | zmienia status egzemplarza i dopisuje zdarzenie do **outbox** |
| `trg_egzemplarze_typ_publikacji` | egzemplarze fizyczne tylko dla książek i czasopism |
| `trg_*_outbox` | zmiany czytelników, adresów, publikacji i zasobów filii trafiają do outbox |
| `v_zalegle_zwroty`, `v_saldo_czytelnikow`, `v_dostepnosc_publikacji`, `v_outbox_problemy` | widoki raportowe i monitoring synchronizacji |

**Złożenie wypożyczenia jako jedna transakcja.** Aplikacja wywołuje `fn_wypozycz` w jednej transakcji.
Błąd na dowolnym kroku (egzemplarz w innej filii, kolizja terminów, przekroczony limit) wycofuje
całość – nie zostaje ani nagłówek, ani pozycje, ani płatność, ani zdarzenie w outbox. Skrypt
`scripts/demo.py` pokazuje to na żywo (liczba wypożyczeń, rezerwacji i zdarzeń przed i po błędzie
jest identyczna).

**Indeksy uzasadnione planem wykonania.** Każde zapytanie zmierzyliśmy bez indeksu i z indeksem
(`EXPLAIN (ANALYZE, BUFFERS)`, pełne plany w `docs/wyniki/explain.md`):

{{explain}}

E1: indeks `(czytelnik_id, data_od DESC)` zamienia pełny skan tabeli rezerwacji na Bitmap Index Scan
(historia w profilu czytelnika, liczenie aktywnych pozycji w wyzwalaczu). E2: **indeks częściowy**
`WHERE status = 'wypozyczona'` obejmuje tylko kilka procent wierszy – szybkie wyszukiwanie zaległych
zwrotów. E3: indeks na `data_platnosci` dla raportu przychodu. Przy rosnącej liczbie danych różnica
rośnie, bo skan sekwencyjny jest liniowy, a indeks logarytmiczny.

<!-- nowa_strona -->

## 3. Model dokumentowy (MongoDB)

Trzy kolekcje: `publikacje` (opis, pole `sql_id` = `publikacja_id` z SQL), `recenzje` (ocena 1–5, treść,
data, `czytelnik_id`, `publikacja_id`) i `zdarzenia` (wyświetlenie, wyszukiwanie, dodanie do koszyka,
rezerwacja, wypożyczenie, zwrot – z sygnaturą czasu). Przykładowy dokument książki (skrócony):

```json
{ "sql_id": 34, "typ": "ksiazka", "tytul": "Bazy danych. Kompendium wiedzy",
  "rok_wydania": 2022, "jezyk": "pl",
  "autorzy": [ {"autor_id": 37, "imie": "Kazimierz", "nazwisko": "Erdmann",
                "afiliacja": "Wydział Informatyki", "rola": "autor"}, ... ],
  "dziedziny": ["informatyka", "historia"],
  "slowa_kluczowe": ["uczenie maszynowe", "bazy danych", "informatyka"],
  "parametry": { "isbn": "978-1-387-58428-4", "wydawnictwo": "Oficyna Wierchy",
                 "liczba_stron": 318, "oprawa": "miekka", "wydanie": 2,
                 "spis_tresci": [ {"nr": 1, "tytul": "Uczenie maszynowe", "strona": 1}, ... ] },
  "zdjecia": [ {"url": "https://okladki.bibliohub.example/34/1.jpg", "glowne": true} ],
  "statystyki": { "liczba_recenzji": 17, "srednia_ocena": 3.71 } }
```

Cztery typy mają różne `parametry`: **artykuł** – `doi`, zagnieżdżony `czasopismo {tytul, issn, punkty}`,
`strony {od, do}`, `recenzowany`, `open_access`; **e-book** – tablica `formaty [{format, rozmiar_mb}]`,
`drm`, `licencja {typ, max_jednoczesnych}`, `url_dostepu`; **czasopismo** – `issn`, `czestotliwosc`,
`punkty_ministerialne`, tablica `numery [{numer, artykulow, temat_przewodni}]`.

**Walidacja `$jsonSchema`.** Dla pól wspólnych: typy, zakresy (`rok_wydania` 1450–2100, `sql_id` ≥ 1),
`enum` typu, niepusta tablica `autorzy` z wymaganymi `autor_id`, `imie`, `nazwisko`, kod języka (wzorzec).
Dodatkowo `anyOf` wymaga kluczowych parametrów każdego typu (np. książka bez `isbn` lub `oprawa` zostanie
odrzucona). Walidowane są też `recenzje` (ocena 1–5) i `zdarzenia` (słownik typów).

**Embedding czy referencja – uzasadnienie.**

| Dane | Decyzja | Dlaczego |
|---|---|---|
| autorzy w publikacji | **zagnieżdżeni** (kopia imienia i nazwiska + `autor_id`) | zawsze wyświetlani razem z publikacją, lista krótka i niemal niezmienna; `autor_id` pozwala połączyć z węzłem `Autor` w Neo4j |
| parametry, spis treści, formaty, numery, zdjęcia | **zagnieżdżone** | należą wyłącznie do jednej publikacji, nie są współdzielone, czytane jednym zapytaniem |
| recenzje | **osobna kolekcja** (referencja `publikacja_id`) | liczba nieograniczona (limit 16 MB dokumentu), zapisywane niezależnie przez wielu czytelników, sortowane i stronicowane osobno |
| podsumowanie recenzji | **zagnieżdżone** `statystyki` (wzorzec *computed*) | strona publikacji potrzebuje średniej bez agregacji przy każdym odczycie; przeliczane potokiem z `$merge` po dodaniu recenzji |
| zdarzenia | **osobna kolekcja** | bardzo duży wolumen, zapis typu „dopisz”, automatyczne usuwanie po 90 dniach (TTL) |
| egzemplarze, dostępność, ceny | **w SQL**, nie w MongoDB | dotyczą pieniędzy i dostępności – wymagają transakcji i ograniczeń |

**Indeksy:** unikalny `sql_id`; **złożony** `{typ, dziedziny, rok_wydania}` (filtrowanie katalogu i sortowanie);
**tekstowy** na `tytul` (waga 10), `slowa_kluczowe` i `autorzy.nazwisko` (5), `opis` (1) – wyszukiwarka;
**TTL** `{ts}` z `expireAfterSeconds = 7 776 000` (90 dni) na `zdarzenia`; unikalny częściowy `outbox_id`
(idempotencja synchronizacji); `{publikacja_id, data}` i unikalny `{czytelnik_id, publikacja_id}` na recenzjach.

**Potoki agregacji** (`app/mongo_zapytania.py`): (A1) średnia ocena i liczba recenzji – `$group`, `$lookup`,
`$unwind`, `$filter`; (A2) lejek „wyświetlenie → koszyk → wypożyczenie” dla kategorii – `$group`,
`$addToSet`, `$lookup`, `$reduce`/`$setUnion`, `$arrayToObject`; (A3) najpopularniejsze frazy w każdym
tygodniu – `$isoWeek`, `$push`, `$slice`; (A4) przekrój katalogu – `$facet` z czterema `$bucket`/`$group`
i `$unwind` po słowach kluczowych; (A5) ranking autorów – `$unwind` po zagnieżdżonej tablicy; oraz
potok `$merge` odświeżający `statystyki`.

**Wyszukiwarka z filtrami zależnymi od typu** (`GET /katalog/szukaj`): każdy typ ma własną listę
dozwolonych filtrów, tłumaczonych na zapytanie, np. `typ=ksiazka&oprawa=twarda&min_stron=300` →
`{"typ": "ksiazka", "parametry.oprawa": "twarda", "parametry.liczba_stron": {"$gte": 300}}`, a
`typ=ebook&format=epub&drm=false` → `{"parametry.formaty": {"$elemMatch": {"format": "EPUB"}}, "parametry.drm": false}`.
Filtr niepasujący do typu (np. `format` dla książki) jest odrzucany z czytelnym komunikatem.

<!-- nowa_strona -->

## 4. Model grafowy (Neo4j)

![Model grafu](diagramy/graf.png){szer=16}

Węzły: `Czytelnik`, `Publikacja`, `Kategoria` (dziedzina nauki), `Autor`, `Miasto`, `Filia`.
Relacje: `WYPOZYCZYL {rezerwacja_id, data, dni}` i `ZAREZERWOWAL {rezerwacja_id, data_od, data_do}`
(odpowiedniki WYPOZYCZYL/KUPIL), `OCENIL {ocena}`, `NALEZY_DO`, `CYTUJE` (odpowiednik PASUJE_DO),
`NAPISAL`, `MIESZKA_W`, `W_MIESCIE`, `POSIADA {liczba_egz}` oraz `POLACZENIE {km}` między miastami.

**Ograniczenia i idempotentny zapis.** `CREATE CONSTRAINT ... REQUIRE n.<id> IS UNIQUE` dla każdego
typu węzła i indeksy na `rezerwacja_id` w relacjach. Wszystkie zapisy (generator, synchronizacja,
uzgadnianie) używają `MERGE` po identyfikatorze – ponowne załadowanie lub ponowne przetworzenie
zdarzenia nie tworzy duplikatów. Relacja `WYPOZYCZYL` jest scalana po `rezerwacja_id`, więc kolejne
wypożyczenia tej samej książki przez tę samą osobę to osobne relacje, a powtórka tego samego – nie.

**Zapytania** (`neo4j/zapytania.cypher`, 11 zapytań; wszystkie z agregacjami, `WITH` i/lub `OPTIONAL MATCH`):

- **Q1 czytali_tez** – „czytelnicy, którzy wypożyczyli X, wypożyczyli też…”, ranking wg liczby wspólnych
  czytelników, z pominięciem pozycji, które czytelnik już ma (`NOT EXISTS {...}`);
- **Q2 powiazane_z_koszykiem** – lektury połączone cytowaniami z pozycjami w koszyku, także pośrednio
  (`[:CYTUJE*1..2]`), sortowane po liczbie kroków i średniej ocenie (`OPTIONAL MATCH`);
- **Q3 podobni_czytelnicy** – 5 najbardziej podobnych czytelników: współczynnik Jaccarda wspólnie
  wypożyczonych publikacji i średnia różnica ocen;
- **Q4 najblizsza_filia_z_publikacja** – ścieżki zmiennej długości `[:POLACZENIE*0..5]`, suma km przez
  `reduce(km = 0, r IN relationships(trasa) | km + r.km)`, najkrótsza trasa do filii posiadającej publikację;
- Q5 filie wg odległości (dla funkcji przekrojowej), Q6 rekomendacje kolaboracyjne do profilu, Q7 rekomendacje
  „na start”, Q8 najczęściej cytowane w dziedzinach (TOP 3 przez `collect(...)[0..3]`), Q9 współpraca autorów,
  Q10 „liczba Erdősa” – `shortestPath` w sieci współautorstwa, Q11 aktywność miast a sieć filii.


```cypher
// Q4 – najbliższa filia z publikacją (suma kilometrów po relacjach ścieżki)
MATCH (c:Czytelnik {czytelnik_id: $czytelnik_id})-[:MIESZKA_W]->(start:Miasto)
MATCH (f:Filia)-[pos:POSIADA]->(:Publikacja {publikacja_id: $publikacja_id})
WHERE pos.liczba_egz > 0
MATCH (f)-[:W_MIESCIE]->(cel:Miasto)
MATCH trasa = (start)-[:POLACZENIE*0..5]-(cel)
WITH f, cel, pos, trasa, reduce(km = 0, r IN relationships(trasa) | km + r.km) AS km
ORDER BY km
WITH f, cel, pos, collect({km: km, przez: [m IN nodes(trasa) | m.nazwa]})[0] AS najkrotsza
RETURN f.nazwa AS filia, cel.nazwa AS miasto, najkrotsza.km AS km, najkrotsza.przez AS trasa
ORDER BY km LIMIT $limit
```

<!-- nowa_strona -->

## 5. Integracja trzech baz

**Wspólne identyfikatory.** `czytelnik_id`, `publikacja_id`, `filia_id`, `miasto_id` nadaje PostgreSQL;
w MongoDB są w polach `sql_id`, `czytelnik_id`, `publikacja_id`, w Neo4j – we właściwościach węzłów objętych
ograniczeniem unikalności. `autor_id` pochodzi z katalogu (MongoDB) i jest właściwością węzła `Autor`.

**Mechanizm synchronizacji: tabela outbox (Transactional Outbox).**

1. Wyzwalacze dopisują zdarzenie (`WYPOZYCZENIE`, `ZWROT`, `REZERWACJA_UTWORZONA`, `ANULOWANIE`,
   `CZYTELNIK_ZAPISANY`, `ADRES_ZAPISANY`, `PUBLIKACJA_ZAPISANA`, `ZASOB_FILII_ZMIENIONY`) do tabeli `outbox`
   **w tej samej transakcji** co zmiana danych. Nie da się więc zatwierdzić wypożyczenia bez zdarzenia
   ani zapisać zdarzenia dla wycofanej transakcji.
2. Osobny proces `python -m app.sync` co 2 s pobiera zdarzenia w kolejności `outbox_id`
   (`FOR UPDATE SKIP LOCKED` – można uruchomić kilka procesów) i zapisuje je w MongoDB (dokument
   w `zdarzenia`) i Neo4j (relacja `WYPOZYCZYL`/`ZAREZERWOWAL`, węzły, `POSIADA`), po czym oznacza je jako
   przetworzone.
3. Każdy zapis jest **idempotentny**: MongoDB – upsert po unikalnym `outbox_id`, Neo4j – `MERGE` po
   `rezerwacja_id` i identyfikatorach węzłów, a `POSIADA` jest liczone od nowa z SQL (stan docelowy, a nie przyrost).

Wybraliśmy outbox zamiast zapisu bezpośrednio po `COMMIT`, bo zapis z aplikacji ginie, gdy aplikacja
padnie między `COMMIT` a zapisem do drugiej bazy, a outbox jest trwały. Okresowy skrypt
(`scripts/uzgodnij.py`) to druga linia obrony.

**Co się stanie, gdy zapis do SQL się uda, a do Neo4j nie?**
Wypożyczenie jest zatwierdzone w PostgreSQL – czytelnik ma książkę, a egzemplarz jest niedostępny,
bo o dostępności decyduje tylko SQL. W tabeli `outbox` zostaje nieprzetworzone zdarzenie. Proces synchronizacji
zapisuje błąd (`proby + 1`, `ostatni_blad`) i wyznacza ponowienie z rosnącym odstępem (2, 4, 8… s, maks. 5 min).
Na tym zdarzeniu się zatrzymuje, żeby nie zmienić kolejności (np. anulowanie przed rezerwacją). Przez
ten czas Neo4j jest „o krok w tyle”: rekomendacje nie uwzględniają tego jednego wypożyczenia, ale nic
nie jest błędne finansowo ani co do dostępności. Gdy Neo4j wraca, ponowienie przetwarza zaległe zdarzenia
– system wraca do spójności (*eventual consistency*). Jeśli MongoDB zdążył zapisać zdarzenie przed awarią
Neo4j, ponowienie nie tworzy duplikatu (upsert po `outbox_id`). Jeśli zapis do Neo4j się udał, ale nie
zdążyliśmy oznaczyć zdarzenia jako przetworzonego, powtórka też niczego nie dubluje (`MERGE`). Po 10
nieudanych próbach zdarzenie trafia do widoku `v_outbox_problemy` (monitoring), a `scripts/uzgodnij.py
--napraw` porównuje Neo4j i MongoDB z SQL i usuwa rozbieżności. Scenariusz jest pokazany w `scripts/demo.py`
(kroki 5–6): sterownik Neo4j z błędnym portem, błąd w `v_outbox_problemy`, przywrócenie, przetworzenie.

**Funkcje przekrojowe** (`app/uslugi.py`, dostępne przez API):

| Funkcja | PostgreSQL | MongoDB | Neo4j |
|---|---|---|---|
| Strona publikacji `GET /publikacje/{id}` | wartość, wolne egzemplarze w filiach w terminie (`fn_dostepne_egzemplarze`) | opis, parametry, statystyki i ostatnie recenzje; zapis zdarzenia „wyświetlenie” | „powiązane lektury” (cytowania do 2 kroków), „czytali też” |
| Najbliższy dostępny egzemplarz `GET /publikacje/{id}/najblizsza-filia` | wolne egzemplarze w terminie we wszystkich filiach – jedno zapytanie | – | filie posortowane wg km od miejsca zamieszkania (`reduce`) |
| Profil czytelnika `GET /czytelnicy/{id}/profil` | dane, historia wypożyczeń, zaległości, saldo kar | ostatnio oglądane (agregacja), liczba recenzji | rekomendacje kolaboracyjne, podobni czytelnicy |

## 6. Dane testowe

Generator (`scripts/generuj_dane.py`, Faker `pl_PL`, stałe ziarno) tworzy wszystkie dane najpierw w pamięci,
a potem ładuje je do trzech baz, więc dane są spójne. Wypożyczenia nie są losowane niezależnie, tylko
**symulowane dzień po dniu przez 2 lata**: czytelnik przychodzi do najbliższej filii, wybiera publikacje
ze swoich dziedzin, wypożycza wolny egzemplarz, oddaje go w terminie albo z opóźnieniem (kara).
Dzięki temu dane spełniają wszystkie ograniczenia (EXCLUDE, limity, statusy), a rekomendacje mają sens.
Zdarzenia obejmują ostatnie 85 dni (TTL usuwa starsze niż 90). Liczności po załadowaniu:

{{tabela:licznosci.md:licznosci|wiersze=40}}

<!-- nowa_strona -->

## 7. Wybrane zapytania z wynikami

Pełne wyniki wszystkich zapytań: `docs/wyniki/sql.md`, `mongo.md`, `neo4j.md` (generuje je `python -m scripts.raporty`).

**SQL – przychód miesięczny** (funkcje okna: suma narastająca w roku `SUM() OVER (PARTITION BY rok ORDER BY miesiąc)`,
zmiana miesiąc do miesiąca `LAG()`, średnia krocząca 3 mies. `AVG() OVER (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`):

{{tabela:sql.md:przychod_miesieczny|wiersze=7}}

**SQL – najczęściej wypożyczane** (`DENSE_RANK() OVER (PARTITION BY typ ...)`, udział w typie):

{{tabela:sql.md:najczesciej_wypozyczane|kolumny=typ,miejsce,tytul,wypozyczen,czytelnikow,udzial_w_typie_proc|wiersze=6}}

**SQL – wykorzystanie egzemplarzy w poprzednim miesiącu** (procent dni wypożyczenia; część wspólna przedziałów `daterange * daterange`):

{{tabela:sql.md:wykorzystanie_filii}}

**SQL – czytelnicy z zaległymi zwrotami** (widok `v_zalegle_zwroty`, `RANK() OVER`):

{{tabela:sql.md:zalegle_zwroty|kolumny=miejsce,czytelnik,typ_czytelnika,przetrzymanych,max_dni_po_terminie,naliczana_kara_razem|wiersze=6}}

**MongoDB – lejek „wyświetlenie → koszyk → wypożyczenie” wg kategorii (30 dni).** Artykuły i e-booki nie
mają egzemplarzy fizycznych, więc nie mają wypożyczeń:

{{tabela:mongo.md:lejek}}

**MongoDB – średnia ocena i liczba recenzji** (co najmniej 5 recenzji):

{{tabela:mongo.md:oceny_publikacji|kolumny=publikacja_id,tytul,typ,srednia,liczba,piatek|wiersze=6}}

**MongoDB – najpopularniejsze frazy w tygodniach**:

{{tabela:mongo.md:top_frazy}}

**MongoDB – wyszukiwarka z filtrami parametrów** (książki w twardej oprawie, ≥ 300 stron):

{{tabela:mongo.md:szukaj_ksiazki|kolumny=sql_id,tytul,rok,parametry|wiersze=5}}

**Neo4j – „czytali też”** (Q1):

{{tabela:neo4j.md:czytali_tez|wiersze=6}}

**Neo4j – lektury powiązane z koszykiem** (Q2, cytowania do 2 kroków):

{{tabela:neo4j.md:powiazane_z_koszykiem|wiersze=6}}

**Neo4j – podobni czytelnicy** (Q3):

{{tabela:neo4j.md:podobni_czytelnicy}}

**Neo4j – najbliższa filia posiadająca publikację** (Q4, `reduce` po relacjach ścieżki):

{{tabela:neo4j.md:najblizsza_filia_z_publikacja|wiersze=5}}

<!-- nowa_strona -->

## 8. Wnioski – co było łatwe, a co trudne

**PostgreSQL.** *Łatwe:* ograniczenia deklaratywne – `EXCLUDE` z `daterange` rozwiązuje problem
podwójnej rezerwacji jedną linijką i działa także przy równoległych transakcjach; funkcje okna dają
raporty bez pętli w aplikacji. *Trudne:* reguły zależne od innych tabel (limit pozycji, konto aktywne)
wymagają wyzwalacza i blokady wiersza czytelnika, żeby równoległe transakcje nie przekroczyły limitu.
Trzeba było też zdecydować, co robi przetrzymany egzemplarz (jego zakres dat już minął, ale fizycznie go nie ma) –
obsługujemy to w `fn_dostepne_egzemplarze`. Raport wykorzystania ujawnił pułapkę `LEFT JOIN`:
`daterange(NULL, ...)` to zakres nieograniczony, więc potrzebny był `FILTER`.

**MongoDB.** *Łatwe:* różne parametry czterech typów publikacji bez tabel pomocniczych, potoki agregacji
(`$facet` liczy kilka przekrojów w jednym przebiegu), indeks TTL bez kodu sprzątającego. *Trudne:*
walidacja przy elastycznym schemacie – trzeba zdecydować, co jest wspólne (sztywne), a co dowolne
(`anyOf` per typ); brak polskiego stemmera w indeksie tekstowym („bazy” nie znajdzie „bazach”);
decyzje embedding/referencja, które w SQL wynikają z normalizacji, tu trzeba uzasadnić wzorcem dostępu.

**Neo4j.** *Łatwe:* rekomendacje i ścieżki – „czytali też” czy cytowania do 2 kroków to kilka linijek
zamiast wielu złączeń w SQL; `MERGE` z ograniczeniami unikalności daje idempotentny zapis za darmo.
*Trudne:* ścieżki zmiennej długości bez górnego limitu szybko eksplodują (ograniczyliśmy do 5 kroków);
łatwo o iloczyn kartezjański i podwójne liczenie przy kilku `MATCH`/`OPTIONAL MATCH` – trzeba agregować
w `WITH` krok po kroku i używać `count(DISTINCT ...)`.

**Integracja.** Najtrudniejsza część projektu. Trzy bazy nie mają wspólnej transakcji, więc
trzeba zaakceptować spójność ostateczną i zaprojektować ją świadomie: jedno źródło prawdy, outbox
w tej samej transakcji, idempotentne zapisy, zachowanie kolejności, ponawianie z odstępem i skrypt
uzgadniający.

<!-- nowa_strona -->

## 9. Wykorzystanie narzędzi AI

W projekcie korzystaliśmy z asystenta AI Claude (Anthropic). Traktowaliśmy go jak konsultanta, a nie
generator gotowych rozwiązań: tłumaczył pojęcia i składnię, proponował podejście do problemu, pomagał
szukać błędów i przygotowywał elementy pomocnicze. Każdą część przeanalizowaliśmy i przetestowaliśmy
we własnym środowisku.

**Podział odpowiedzialności.** Henryk – PostgreSQL, Dawid – MongoDB, Jakub – Neo4j. Każdy z nas
odpowiada za model swojej bazy i potrafi uzasadnić przyjęte w nim decyzje projektowe.

| Obszar | Nasz wkład | Wsparcie AI |
|---|---|---|
| wybór tematu | wybór tematu „Biblioteka akademicka”, podział ról w zespole | analiza pliku z wymaganiami, uszeregowanie tematów według trudności |
| PostgreSQL | model w 3NF, ograniczenia (`EXCLUDE`, złożone klucze obce, `CHECK`), funkcje `fn_*`, wyzwalacze, widoki, indeksy, raporty | objaśnienie konstrukcji (`daterange`, `FOR UPDATE`, funkcje okna, indeksy częściowe), propozycje rozwiązań, pomoc w debugowaniu |
| MongoDB | struktura kolekcji, decyzje embedding/referencja, walidacja `$jsonSchema`, indeksy, potoki agregacji | objaśnienie operatorów (`$facet`, `$bucket`, `$merge`, `anyOf`), pomoc w budowie potoków |
| Neo4j | model grafu, ograniczenia unikalności, 11 zapytań Cypher | objaśnienie ścieżek zmiennej długości, `reduce`, `shortestPath`, współczynnika Jaccarda; poprawka składni |
| integracja | wybór wzorca outbox, scenariusz awarii Neo4j | wyjaśnienie wzorca Transactional Outbox i idempotentnego zapisu |
| aplikacja i dane | testy API i funkcji przekrojowych | szkielet API w FastAPI, generator danych, skrypty pomocnicze (`demo.py`, `raporty`, EXPLAIN, budowa PDF) |
| dokumentacja | przegląd i poprawki treści | szkice README, INSTRUKCJI, diagramów, raportu i projekt slajdów |

**Uruchomienie i testy.** Środowisko (WSL, Docker, Python) przygotowaliśmy samodzielnie, uruchomiliśmy
bazy, wygenerowaliśmy dane i przeszliśmy cały scenariusz `scripts/demo.py` (8 kroków), w tym na
prawdziwej instancji Neo4j. Zgłaszaliśmy wykryte problemy: zbyt małą liczbę danych z generatora,
zawyżony (~90%) wynik raportu wykorzystania egzemplarzy (pułapka `LEFT JOIN` opisana w punkcie 8),
błędy na diagramach oraz wielominutowe odpowiedzi API pod Windows. Ten ostatni problem zdiagnozowaliśmy
wspólnie z AI: przyczyną było łączenie przez `localhost`/IPv6, a rozwiązaniem – adres `127.0.0.1` i limity czasu.

**Wnioski.** AI znacząco przyspieszyło pracę przy elementach pomocniczych i pomagało zrozumieć mniej
znane konstrukcje, ale wymagało stałej weryfikacji – kilka błędów wyszło dopiero przy uruchomieniu
na prawdziwych danych. Najwięcej nauczyło nas samodzielne testowanie i szukanie przyczyn tych błędów.
