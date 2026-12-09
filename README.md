# BiblioHub – biblioteka akademicka na trzech bazach danych

Projekt zaliczeniowy: **jeden system, trzy bazy danych – PostgreSQL, MongoDB i Neo4j** (polyglot persistence).
Temat: *Biblioteka akademicka* (temat alternatywny z listy).

> **Szczegółowa instrukcja dla Windowsa (instalacja programów, uruchomienie, raport, GitHub, prezentacja): [INSTRUKCJA.md](INSTRUKCJA.md)**

| Baza | Odpowiada za | Dlaczego ta baza |
|---|---|---|
| **PostgreSQL** | czytelnicy, adresy, filie, egzemplarze, rezerwacje, wypożyczenia, kary, płatności | transakcje ACID i ograniczenia integralności – ten sam egzemplarz nie może być wypożyczony dwa razy w tym samym terminie (`EXCLUDE`) |
| **MongoDB** | opisy publikacji (książki, artykuły, e-booki, czasopisma), recenzje, dziennik zdarzeń | każdy typ publikacji ma inne parametry (ISBN/oprawa, DOI/czasopismo, formaty/DRM, ISSN/numery) – elastyczny schemat, agregacje |
| **Neo4j** | sieć cytowań, współautorstwo, rekomendacje lektur, odległości między filiami | zapytania po wielu poziomach relacji i ścieżki w grafie |

---

## 1. Wymagania

* **Docker Desktop** (Windows/macOS) lub Docker + Docker Compose (Linux) – stawia wszystkie trzy bazy,
* **Python 3.11 lub nowszy** (aplikacja, generator, skrypty),
* ok. 2 GB wolnej pamięci RAM.

Bez Dockera też się da – patrz punkt 7.

## 2. Uruchomienie krok po kroku

Wszystkie polecenia wykonuj w katalogu projektu.

**Krok 1. Uruchom bazy danych**

```bash
docker compose up -d
docker compose ps          # poczekaj, aż wszystkie trzy będą "healthy" (ok. 30–60 s)
```

**Krok 2. Przygotuj środowisko Pythona**

```bash
python -m venv .venv
# Windows (PowerShell):   .venv\Scripts\Activate.ps1
# macOS / Linux:          source .venv/bin/activate
pip install -r requirements.txt
```

**Krok 3. Utwórz struktury we wszystkich bazach**

```bash
python -m scripts.setup_bazy --reset
```

Tworzy: tabele, ograniczenia, wyzwalacze, funkcje, widoki i indeksy w PostgreSQL;
kolekcje z walidacją `$jsonSchema` i indeksami (złożony, tekstowy, TTL) w MongoDB;
ograniczenia unikalności w Neo4j.

**Krok 4. Wygeneruj spójne dane testowe**

```bash
python -m scripts.generuj_dane
```

Ok. 320 czytelników, 220 publikacji, ~750 egzemplarzy, ~5 700 rezerwacji/wypożyczeń (2 lata historii),
~3 700 wypożyczeń, ~16 000 zdarzeń, ~1 300 recenzji, ~400 cytowań. Wszystkie dane są fikcyjne (Faker, `pl_PL`).
Te same identyfikatory (`czytelnik_id`, `publikacja_id`, `filia_id`, `miasto_id`, `autor_id`) są we wszystkich bazach.

**Krok 5. Uruchom API i proces synchronizacji** (dwa osobne terminale, oba z aktywnym `.venv`)

```bash
uvicorn app.main:app --reload      # terminal 1 – API
python -m app.sync                 # terminal 2 – synchronizacja outbox -> MongoDB/Neo4j
```

Otwórz **http://localhost:8000/docs** – interaktywna dokumentacja (Swagger), z której można wywołać każdą funkcję.
Neo4j Browser: **http://localhost:7474** (login `neo4j`, hasło `bibliohub123`).

**Krok 6. Scenariusz demonstracyjny (prezentacja)**

```bash
python -m scripts.demo
```

Krok po kroku (Enter = dalej): transakcja wypożyczenia, ROLLBACK po błędzie, blokada nakładających się
terminów, outbox, **awaria Neo4j i powrót do spójności**, zwrot z karą, trzy funkcje przekrojowe.

> Alternatywa: `docker compose --profile app up -d --build` uruchamia API i synchronizację w kontenerach
> (kroki 3–4 wykonaj wtedy przez `docker compose run --rm api python -m scripts.setup_bazy --reset` itd.).

## 3. Najważniejsze endpointy API

| Metoda | Ścieżka | Co robi | Bazy |
|---|---|---|---|
| GET | `/publikacje/{id}?od=&do=&czytelnik_id=` | **strona publikacji** – opis i recenzje, dostępność w terminie, powiązane lektury, „czytali też” | Mongo + SQL + Neo4j |
| GET | `/publikacje/{id}/najblizsza-filia?czytelnik_id=&od=&do=` | **najbliższy dostępny egzemplarz** – filie wg km, wolne egzemplarze w terminie | Neo4j + SQL |
| GET | `/czytelnicy/{id}/profil` | **profil czytelnika** – historia, saldo kar, ostatnio oglądane, rekomendacje, podobni czytelnicy | SQL + Mongo + Neo4j |
| POST | `/wypozyczenia` | wypożyczenie kilku egzemplarzy w jednej transakcji | SQL (→ outbox) |
| POST | `/zwroty/{rezerwacja_id}` | zwrot z naliczeniem kar | SQL (→ outbox) |
| POST / DELETE | `/rezerwacje`, `/rezerwacje/{id}` | rezerwacja wolnego egzemplarza / anulowanie | SQL (→ outbox) |
| POST | `/recenzje` | recenzja | Mongo + Neo4j |
| GET | `/katalog/szukaj?q=&typ=&...` | wyszukiwarka z filtrami zależnymi od typu | Mongo |
| POST | `/rekomendacje/koszyk` | lektury powiązane z koszykiem (cytowania do 2 kroków) | Neo4j |
| GET | `/raporty`, `/raporty/{sql,mongo,neo4j}/{nazwa}` | wszystkie zapytania raportowe | wszystkie |
| GET / POST | `/sync/stan`, `/sync/uruchom` | stan kolejki outbox / ręczne przetworzenie | SQL |

Przykłady:

```bash
curl "http://localhost:8000/publikacje/34?czytelnik_id=5"
curl "http://localhost:8000/publikacje/34/najblizsza-filia?czytelnik_id=5&od=2026-12-01&do=2026-12-14"
curl "http://localhost:8000/czytelnicy/5/profil"
curl "http://localhost:8000/katalog/szukaj?typ=ksiazka&oprawa=twarda&min_stron=300"
curl "http://localhost:8000/katalog/szukaj?typ=ebook&format=epub&drm=false"
curl "http://localhost:8000/katalog/szukaj?q=bazy%20danych"
curl -X POST http://localhost:8000/wypozyczenia -H "Content-Type: application/json" \
     -d '{"czytelnik_id": 5, "filia_id": 1, "egzemplarze": [2, 3]}'
```

## 4. Raporty, plany wykonania, uzgadnianie

```bash
python -m scripts.raporty           # wszystkie zapytania z 3 baz -> docs/wyniki/*.md
python -m scripts.explain_indeksy   # EXPLAIN ANALYZE bez/z indeksem -> docs/wyniki/explain.md
python -m scripts.uzgodnij          # porównanie Neo4j/MongoDB z SQL (raport rozbieżności)
python -m scripts.uzgodnij --napraw # ... i naprawa
python -m scripts.zbuduj_raport     # raport PDF -> docs/raport.pdf (z aktualnymi wynikami)
```

Zapytania można też uruchamiać ręcznie: `sql/10_raporty.sql` (psql / pgAdmin / DBeaver),
`neo4j/zapytania.cypher` (Neo4j Browser – parametry ustawia się `:param czytelnik_id => 5`),
potoki MongoDB są w `app/mongo_zapytania.py` (funkcje `potok_*` zwracają potok do wklejenia w Compass).

## 5. Struktura repozytorium

```
app/
  main.py               API (FastAPI)
  uslugi.py             3 funkcje przekrojowe + operacje (wypożyczenie, zwrot, rezerwacja, recenzja)
  sync.py               proces synchronizacji outbox -> MongoDB, Neo4j (idempotentny, z ponawianiem)
  mongo_schemat.py      kolekcje, walidacja $jsonSchema, indeksy
  mongo_zapytania.py    potoki agregacji, wyszukiwarka z filtrami zależnymi od typu
  db.py, config.py, zapytania.py
sql/
  01_schemat.sql        tabele, PK/FK, NOT NULL, CHECK, UNIQUE, EXCLUDE, outbox
  02_funkcje_wyzwalacze.sql  fn_wypozycz, fn_zwroc, fn_zarezerwuj, fn_dostepne_egzemplarze, 4 wyzwalacze
  03_widoki.sql         v_zalegle_zwroty, v_saldo_czytelnikow, v_dostepnosc_publikacji, v_outbox_problemy
  04_indeksy.sql        indeksy (uzasadnione w docs/wyniki/explain.md)
  10_raporty.sql        zapytania raportowe (funkcje okna)
neo4j/
  01_ograniczenia.cypher   CREATE CONSTRAINT / INDEX
  zapytania.cypher         11 zapytań (rekomendacje, ścieżki, reduce, shortestPath, ...)
  gds_opcjonalne.cypher    PageRank i Louvain (Graph Data Science, opcjonalnie)
scripts/
  setup_bazy.py, generuj_dane.py, demo.py, raporty.py, explain_indeksy.py, uzgodnij.py, zbuduj_raport.py
docs/
  raport.md -> raport.pdf  raport (źródło + PDF)
  diagramy/                ERD, model grafu, architektura (PNG + źródła Graphviz)
  wyniki/                  wyniki zapytań i plany wykonania
docker-compose.yml, Dockerfile, requirements.txt, .env.example
```

## 6. Gdzie jest spełnione każde wymaganie

| Wymaganie | Gdzie |
|---|---|
| SQL: 3NF, PK/FK, NOT NULL, CHECK, UNIQUE | `sql/01_schemat.sql`, ERD `docs/diagramy/erd.png` |
| SQL: baza sama blokuje nakładające się terminy | `EXCLUDE USING gist` w `rezerwacje` (+ obsługa w `fn_zarezerwuj`) |
| SQL: wypożyczenie jako jedna transakcja | `fn_wypozycz` (nagłówek, pozycje, rezerwacje, płatność kaucji, status egzemplarza) |
| SQL: procedura/funkcja, wyzwalacz, widok | 5 funkcji, 4 funkcje wyzwalaczy, 4 widoki |
| SQL: indeksy uzasadnione EXPLAIN | `scripts/explain_indeksy.py` → `docs/wyniki/explain.md` |
| SQL: raporty + funkcja okna | `sql/10_raporty.sql` (7 zapytań, wszystkie z `OVER`) |
| Mongo: ≥4 kategorie, zagnieżdżenia | książka / artykuł / e-book / czasopismo; autorzy, spis treści, formaty, numery, zdjęcia |
| Mongo: `$jsonSchema` | `app/mongo_schemat.py` (pola wspólne + wymagane parametry każdego typu) |
| Mongo: indeks złożony, tekstowy, TTL | `app/mongo_schemat.py` |
| Mongo: ≥4 potoki ($group, $unwind, $lookup, $facet/$bucket) | `app/mongo_zapytania.py` (5 potoków + $merge) |
| Mongo: wyszukiwarka z filtrami kategorii | `szukaj()` / `GET /katalog/szukaj` |
| Neo4j: model, CONSTRAINT, MERGE | `neo4j/01_ograniczenia.cypher`, `scripts/generuj_dane.py`, `app/sync.py` |
| Neo4j: 4 wymagane zapytania + ≥6 z obliczeniami | `neo4j/zapytania.cypher` (Q1–Q11) |
| Integracja: wspólne ID, synchronizacja, awaria | outbox + `app/sync.py` + `scripts/uzgodnij.py`; opis w raporcie |
| 3 funkcje przekrojowe | `app/uslugi.py`, endpointy w tabeli wyżej |
| Dane testowe | `scripts/generuj_dane.py` |

## 7. Uruchomienie bez Dockera

1. Zainstaluj PostgreSQL 16, MongoDB Community Server 7 i Neo4j Desktop (baza 5.x) **albo** użyj darmowych
   usług w chmurze (np. Neon/Supabase dla PostgreSQL, MongoDB Atlas, Neo4j AuraDB Free).
2. W PostgreSQL utwórz bazę i użytkownika (rozszerzenie `btree_gist` jest w standardowej dystrybucji;
   w usługach chmurowych może wymagać włączenia w panelu):
   ```sql
   CREATE USER bibliohub WITH PASSWORD 'bibliohub';
   CREATE DATABASE bibliohub OWNER bibliohub;
   ```
3. Skopiuj `.env.example` do `.env` i wpisz adresy/hasła swoich baz
   (AuraDB: `NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io`, Atlas: `MONGO_URI=mongodb+srv://...`).
4. Wykonaj kroki 2–6 z punktu 2.

## 8. Rozwiązywanie problemów

* **`Couldn't connect to localhost:7687`** – Neo4j jeszcze startuje; poczekaj, aż `docker compose ps` pokaże `healthy`.
* **`Baza SQL zawiera już dane`** przy generatorze – uruchom najpierw `python -m scripts.setup_bazy --reset`.
* **Port zajęty** (np. lokalny PostgreSQL na 5432) – zatrzymaj lokalną usługę albo zmień port w
  `docker-compose.yml` i w `.env`.
* **Zdarzenia nie trafiają do Neo4j** – sprawdź, czy działa `python -m app.sync`, i zobacz `GET /sync/stan`.
* Start od zera: `docker compose down -v` (usuwa dane), potem kroki 1–4.
