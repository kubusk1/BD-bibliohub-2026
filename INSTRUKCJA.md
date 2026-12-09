# Instrukcja krok po kroku (Windows)

Ten plik opisuje wszystko od zera: co pobrać, jak zainstalować, jak uruchomić projekt,
jak zbudować raport PDF, jak wrzucić projekt na GitHuba i jak przygotować prezentację.
Polecenia są dla wiersza polecenia **cmd** (Start → wpisz `cmd` → Enter).

---

## CZĘŚĆ A. Instalacja programów (tylko raz)

### A1. Docker Desktop
Docker uruchamia trzy bazy danych (PostgreSQL, MongoDB, Neo4j) w gotowych „pudełkach”
(kontenerach), więc nie trzeba ich osobno instalować ani konfigurować.

1. Pobierz: https://www.docker.com/products/docker-desktop → „Download for Windows”.
2. Najpierw włącz WSL (potrzebne Dockerowi):
   * Start → wpisz **PowerShell** → prawy przycisk → **Uruchom jako administrator**,
   * wpisz `wsl --install` i poczekaj do końca (na pytanie o metryki można odpowiedzieć `n`),
   * **zrestartuj komputer**.
3. Uruchom instalator Dockera, wybierz **Per-user installation** i **WSL 2** → OK.
4. Uruchom **Docker Desktop** (logowanie można pominąć: „Skip”).
   Na dole okna musi być zielony napis **„Engine running”**.

> Jeśli pojawi się błąd o wirtualizacji („enable virtualization in BIOS”), trzeba ją włączyć
> w ustawieniach BIOS/UEFI komputera (opcja Intel VT-x / AMD SVM / Virtualization).

### A2. Python
1. Pobierz: https://www.python.org/downloads/ (dowolna wersja 3.11 lub nowsza).
2. W pierwszym oknie instalatora **zaznacz „Add python.exe to PATH”**, potem „Install Now”.

### A3. Git (do wysłania projektu na GitHuba)
1. Pobierz: https://git-scm.com/download/win i zainstaluj z ustawieniami domyślnymi.

### A4. (Opcjonalnie) VS Code – wygodny edytor
https://code.visualstudio.com – przydaje się do edycji `docs\raport.md` i przeglądania kodu.

### A5. Sprawdzenie
Otwórz **nowe** okno cmd i wpisz:
```
docker --version
python --version
git --version
```
Każde polecenie powinno wypisać numer wersji. Jeśli `python` nie działa, spróbuj `py --version`
i wtedy w całej instrukcji pisz `py` zamiast `python`.

---

## CZĘŚĆ B. Pierwsze uruchomienie projektu (tylko raz)

### B1. Rozpakuj projekt
Rozpakuj `bibliohub.zip` np. do `C:\projekty\` (prawy przycisk → „Wyodrębnij wszystkie”).
Powinien powstać folder `C:\projekty\bibliohub` (jeśli powstało `C:\projekty\bibliohub\bibliohub`,
używaj tej dłuższej ścieżki).

### B2. Wejdź do folderu projektu
```
cd C:\projekty\bibliohub
dir
```
Na liście muszą być m.in. `docker-compose.yml`, `README.md`, `requirements.txt`.

### B3. Uruchom bazy danych
Docker Desktop musi być włączony („Engine running”).
```
docker compose up -d
```
Za pierwszym razem Docker pobiera obrazy baz – kilka minut. Następnie sprawdź stan:
```
docker compose ps
```
Powtarzaj, aż przy **wszystkich trzech** (`bibliohub-postgres`, `bibliohub-mongo`, `bibliohub-neo4j`)
będzie `(healthy)`. Neo4j startuje najdłużej (ok. 1 minuty).

### B4. Przygotuj środowisko Pythona
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
* Po aktywacji na początku linii widać `(.venv)`.
* Instalacja ma się skończyć napisem `Successfully installed ...`.
* **W każdym nowym oknie cmd trzeba ponownie wpisać `cd ...` i `.venv\Scripts\activate`.**

> Jeśli `pip install` kończy się błędem (np. „Failed building wheel”), zainstaluj dodatkowo
> Pythona 3.12 z python.org i utwórz środowisko na nim:
> ```
> rmdir /s /q .venv
> py -3.12 -m venv .venv
> .venv\Scripts\activate
> pip install -r requirements.txt
> ```

### B5. Utwórz struktury we wszystkich bazach
```
python -m scripts.setup_bazy --reset
```
Oczekiwany wynik: kilka linii „PostgreSQL: wykonano …”, „MongoDB: …”, „Neo4j: …”, „Gotowe.”

### B6. Wygeneruj dane testowe
```
python -m scripts.generuj_dane
```
Oczekiwany wynik: liczby wygenerowanych rekordów i trzy linie „… załadowany”, na końcu „Gotowe.”

---

## CZĘŚĆ C. Uruchomienie aplikacji

Potrzebne są **dwa okna cmd**, które zostają otwarte w trakcie pracy.

**Okno 1 – API:**
```
cd C:\projekty\bibliohub
.venv\Scripts\activate
uvicorn app.main:app --reload
```
Poczekaj na napis `Application startup complete`.

**Okno 2 – synchronizacja baz:**
```
cd C:\projekty\bibliohub
.venv\Scripts\activate
python -m app.sync
```

**W przeglądarce:**
* **http://localhost:8000/docs** – wszystkie funkcje projektu. Rozwiń wybraną funkcję →
  „Try it out” → wpisz parametry (np. `publikacja_id` = 34, `czytelnik_id` = 5) → „Execute”.
  Najważniejsze do pokazania:
  * `GET /publikacje/{publikacja_id}` – strona publikacji (3 bazy naraz),
  * `GET /publikacje/{publikacja_id}/najblizsza-filia` – najbliższa filia z wolnym egzemplarzem,
  * `GET /czytelnicy/{czytelnik_id}/profil` – profil czytelnika z rekomendacjami,
  * `GET /katalog/szukaj` – wyszukiwarka (np. `typ` = ksiazka, a w polu filtrów `oprawa=twarda`),
  * `GET /raporty` – lista wszystkich zapytań raportowych.
* **http://localhost:7474** – Neo4j Browser (login `neo4j`, hasło `bibliohub123`).
  Wpisz np. `MATCH (n) RETURN n LIMIT 50`, żeby zobaczyć graf.

**Podgląd baz innymi programami (opcjonalnie):**
* PostgreSQL – pgAdmin lub DBeaver: host `localhost`, port `5432`, baza / użytkownik / hasło `bibliohub`.
* MongoDB – MongoDB Compass: adres `mongodb://localhost:27017`, baza `bibliohub`.

---

## CZĘŚĆ D. Raport PDF z aktualnymi wynikami

W **trzecim** oknie cmd (bazy muszą działać):
```
cd C:\projekty\bibliohub
.venv\Scripts\activate
python -m scripts.explain_indeksy
python -m scripts.raporty
```
Otwórz plik `docs\raport.md` (Notatnik lub VS Code) i uzupełnij:
1. **Zespół** – imiona i nazwiska,
2. **Repozytorium** – link do GitHuba (po wykonaniu części E),
3. **Sekcja 9 „Wykorzystanie narzędzi AI”** – opiszcie zgodnie z prawdą, do czego używaliście AI
   (to wymóg regulaminu).

Zapisz plik i zbuduj PDF:
```
python -m scripts.zbuduj_raport
```
Gotowy raport: `docs\raport.pdf`.

---

## CZĘŚĆ E. Wysłanie projektu na GitHuba

1. Załóż konto na https://github.com (jeśli nie masz).
2. Kliknij **„+” → „New repository”**, nazwa `bibliohub`, **nie** zaznaczaj „Add a README file”
   → „Create repository”.
3. W oknie cmd (w folderze projektu):
```
git config --global user.name "Imię Nazwisko"
git config --global user.email "twoj@email"
git init
git add .
git commit -m "Projekt BiblioHub"
git branch -M main
git remote add origin https://github.com/TWOJ_LOGIN/bibliohub.git
git push -u origin main
```
Za pierwszym razem otworzy się okno logowania do GitHuba. Folder `.venv` nie zostanie wysłany
(tak ma być – jest w `.gitignore`).

4. Pozostałe osoby z zespołu: w repozytorium **Settings → Collaborators → Add people**.

Po każdej zmianie (np. poprawionym raporcie):
```
git add .
git commit -m "opis zmiany"
git push
```

**Na platformę Delta oddajecie:** link do repozytorium, a w repozytorium są README.md
i `docs\raport.pdf`.

---

## CZĘŚĆ F. Prezentacja (10–15 minut na zajęciach)

Przed zajęciami uruchom wszystko według części C (bazy, okno 1, okno 2).

Proponowany przebieg:
1. **ok. 2 min – temat i podział danych**: co jest w której bazie i dlaczego
   (tabela i diagram architektury z rozdziału 1 raportu).
2. **ok. 7 min – demonstracja** w trzecim oknie cmd:
   ```
   python -m scripts.demo
   ```
   Każdy krok uruchamia się klawiszem Enter: wypożyczenie jako jedna transakcja, wycofanie całości
   przy błędzie, blokada podwójnej rezerwacji, outbox, **awaria Neo4j i powrót do spójności**,
   zwrot z karą, trzy funkcje przekrojowe. Można też pokazać `http://localhost:8000/docs`.
3. **ok. 3 min – decyzje i wnioski**: dlaczego SQL jest źródłem prawdy, co się dzieje, gdy zapis do
   SQL się uda, a do Neo4j nie (rozdział 5 raportu), co było łatwe i trudne (rozdział 8).
4. **Pytania prowadzącego.** Pamiętajcie: każda osoba musi umieć wyjaśnić każdą część projektu
   i zmodyfikować zapytanie na żywo (np. w `sql\10_raporty.sql` albo w Neo4j Browser).

Uruchomienie demo jeszcze raz (od czystych danych):
```
python -m scripts.setup_bazy --reset
python -m scripts.generuj_dane
```

---

## CZĘŚĆ G. Kolejne dni pracy

1. Uruchom **Docker Desktop**.
2. W cmd:
   ```
   cd C:\projekty\bibliohub
   docker compose start
   ```
3. Otwórz okna 1 i 2 jak w części C.

Części B5 i B6 **nie** powtarzasz – dane zostają w bazach.

| Polecenie | Co robi |
|---|---|
| `docker compose ps` | czy bazy działają |
| `docker compose stop` | zatrzymuje bazy (dane zostają) |
| `docker compose start` | włącza bazy ponownie |
| `docker compose down -v` | usuwa bazy **razem z danymi** – potem trzeba B3, B5, B6 |
| `Ctrl + C` w oknie 1 / 2 | zatrzymuje API / synchronizację |

---

## CZĘŚĆ H. Najczęstsze problemy

| Komunikat | Rozwiązanie |
|---|---|
| `docker: command not found` / `cannot connect to the Docker daemon` | uruchom Docker Desktop i poczekaj na „Engine running” |
| `port is already allocated` (5432, 27017, 7687) | na komputerze działa już inna baza – zatrzymaj ją w `services.msc` albo zmień port w `docker-compose.yml` i `.env` |
| `Couldn't connect to localhost:7687` | Neo4j jeszcze startuje – poczekaj na `(healthy)` w `docker compose ps` |
| `No module named ...` | nie aktywowano `.venv` w tym oknie: `.venv\Scripts\activate` |
| `'python' is not recognized` | użyj `py` zamiast `python` albo zainstaluj Pythona ponownie z zaznaczonym „Add to PATH” |
| `Baza SQL zawiera już dane` | najpierw `python -m scripts.setup_bazy --reset` |
| Funkcje w /docs ładują się bardzo długo | otwórz `GET /diagnostyka` w /docs – pokaże, która baza nie odpowiada i ile trwa połączenie; czas każdego zapytania widać też w oknie 1. Jeśli masz własny plik `.env`, wpisz w nim `127.0.0.1` zamiast `localhost` |
| Zdarzenia nie trafiają do Neo4j/MongoDB | sprawdź, czy działa okno 2 (`python -m app.sync`), i otwórz `GET /sync/stan` w /docs |
