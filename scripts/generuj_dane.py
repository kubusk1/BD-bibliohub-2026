"""Generator spójnych danych testowych dla PostgreSQL, MongoDB i Neo4j.

    python -m scripts.generuj_dane                # domyślne rozmiary
    python -m scripts.generuj_dane --czytelnicy 400 --publikacje 300

Wszystkie dane są fikcyjne (biblioteka Faker, locale pl_PL). Ziarno losowości
jest stałe, więc każde uruchomienie daje te same dane (względem dzisiejszej daty).

Kolejność: dane powstają najpierw w pamięci, potem są ładowane do:
  1) PostgreSQL – w jednej transakcji, z wyłączonym outboxem (bulk_load),
  2) MongoDB   – publikacje, recenzje, zdarzenia,
  3) Neo4j     – węzły i relacje przez MERGE (ponowne uruchomienie nie dubluje).
Wspólne identyfikatory: czytelnik_id, publikacja_id, filia_id, miasto_id (z SQL)
oraz autor_id (MongoDB + Neo4j).
"""
import argparse
import heapq
import io
import math
import random
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import date, datetime, time as dtime, timedelta, timezone

from faker import Faker

from app import config
from app.db import mongo_db, neo4j_driver, pg_connect
from app.mongo_zapytania import odswiez_statystyki
from scripts import slowniki as S

ZIARNO = 42
DZIS = date.today()
DNI_SYMULACJI = 730                       # 2 lata historii wypożyczeń
DNI_ZDARZEN = 85                          # zdarzenia z ostatnich 85 dni (TTL = 90 dni)
STAWKA_KARY = 0.50
NIESKONCZONOSC = date(9999, 12, 31)

TYPY_CZYT = {  # typ: (waga, max_dni, max_wypozyczen, kaucja, prefiks karty)
    "student": (60, 30, 10, 0.0, "ST"),
    "doktorant": (10, 60, 20, 0.0, "DR"),
    "pracownik": (18, 90, 30, 0.0, "PR"),
    "zewnetrzny": (12, 21, 3, 30.0, "ZW"),
}

rnd = random.Random(ZIARNO)
fake = Faker("pl_PL")
Faker.seed(ZIARNO)


def ascii_(tekst: str) -> str:
    t = tekst.replace("ł", "l").replace("Ł", "L")
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower().replace(" ", "")


def wielka(t: str) -> str:
    return t[:1].upper() + t[1:]


def losowa_data(od: date, do: date) -> date:
    if do <= od:
        return od
    return od + timedelta(days=rnd.randint(0, (do - od).days))


def dt(d: date, godz: int | None = None) -> datetime:
    g = godz if godz is not None else rnd.randint(8, 19)
    return datetime.combine(d, dtime(g, rnd.randint(0, 59), rnd.randint(0, 59)), tzinfo=timezone.utc)


# =============================================================================
# 1. Dane w pamięci
# =============================================================================
class Dane:
    def __init__(self, n_czytelnikow: int, n_publikacji: int, wizyt_dziennie: float, n_sesji: int):
        self.n_czytelnikow = n_czytelnikow
        self.n_publikacji = n_publikacji
        self.wizyt_dziennie = wizyt_dziennie
        self.n_sesji = n_sesji

        self.miasta, self.polaczenia, self.filie = [], [], []
        self.czytelnicy, self.adresy = [], []
        self.autorzy, self.publikacje, self.cytowania = [], [], []
        self.egzemplarze, self.rezerwacje = [], []
        self.wypozyczenia, self.pozycje = [], []
        self.kary, self.platnosci = [], []
        self.recenzje, self.zdarzenia = [], []

    # ------------------------------------------------------------- geografia
    def generuj_geografie(self):
        for i, (nazwa, woj) in enumerate(S.MIASTA, 1):
            self.miasta.append({"miasto_id": i, "nazwa": nazwa, "wojewodztwo": woj})
        self.miasto_id = {m["nazwa"]: m["miasto_id"] for m in self.miasta}
        for a, b, km in S.POLACZENIA:
            self.polaczenia.append({"z": self.miasto_id[a], "do": self.miasto_id[b], "km": km})
        for i, (nazwa, miasto, ulica, kod, waga) in enumerate(S.FILIE, 1):
            self.filie.append({"filia_id": i, "nazwa": nazwa, "miasto_id": self.miasto_id[miasto],
                               "ulica": ulica, "kod_pocztowy": kod, "_waga": waga})
        # odległości drogowe (Dijkstra) -> najbliższa filia dla każdego miasta
        graf = defaultdict(list)
        for p in self.polaczenia:
            graf[p["z"]].append((p["do"], p["km"]))
            graf[p["do"]].append((p["z"], p["km"]))
        self.najblizsze_filie = {}
        self.filie_najblizszego_miasta = {}
        for m in self.miasta:
            odl = {m["miasto_id"]: 0}
            kolejka = [(0, m["miasto_id"])]
            while kolejka:
                d, u = heapq.heappop(kolejka)
                if d > odl.get(u, math.inf):
                    continue
                for v, w in graf[u]:
                    if d + w < odl.get(v, math.inf):
                        odl[v] = d + w
                        heapq.heappush(kolejka, (d + w, v))
            self.najblizsze_filie[m["miasto_id"]] = sorted(
                self.filie, key=lambda f: (odl.get(f["miasto_id"], math.inf), -f["_waga"]))
            # filie w najbliższym mieście (np. trzy filie w Krakowie)
            min_odl = odl.get(self.najblizsze_filie[m["miasto_id"]][0]["miasto_id"])
            self.filie_najblizszego_miasta[m["miasto_id"]] = [
                f for f in self.filie if odl.get(f["miasto_id"]) == min_odl]

    # ------------------------------------------------------------- czytelnicy
    def generuj_czytelnikow(self):
        typy = list(TYPY_CZYT)
        wagi_typow = [TYPY_CZYT[t][0] for t in typy]
        miasta_nazwy = list(S.WAGI_MIAST)
        miasta_wagi = list(S.WAGI_MIAST.values())
        dziedziny = list(S.DZIEDZINY)
        uzyte_maile = set()
        start_sym = DZIS - timedelta(days=DNI_SYMULACJI)
        for i in range(1, self.n_czytelnikow + 1):
            typ = rnd.choices(typy, wagi_typow)[0]
            plec_m = rnd.random() < 0.5
            imie = fake.first_name_male() if plec_m else fake.first_name_female()
            nazwisko = fake.last_name_male() if plec_m else fake.last_name_female()
            baza = f"{ascii_(imie)}.{ascii_(nazwisko)}"
            domena = {"student": "student.bibliohub.example", "doktorant": "phd.bibliohub.example",
                      "pracownik": "bibliohub.example", "zewnetrzny": "poczta.example"}[typ]
            email, n = f"{baza}@{domena}", 1
            while email in uzyte_maile:
                n += 1
                email = f"{baza}{n}@{domena}"
            uzyte_maile.add(email)
            rejestracja = (losowa_data(date(2019, 1, 1), start_sym) if rnd.random() < 0.85
                           else losowa_data(start_sym, DZIS - timedelta(days=30)))
            miasto = rnd.choices(miasta_nazwy, miasta_wagi)[0]
            self.czytelnicy.append({
                "czytelnik_id": i,
                "numer_karty": f"{TYPY_CZYT[typ][4]}{rnd.randint(0, 99_999_999):08d}",
                "imie": imie, "nazwisko": nazwisko, "email": email,
                "telefon": f"+48 {rnd.randint(500, 899)} {rnd.randint(100, 999)} {rnd.randint(100, 999)}",
                "typ": typ, "data_rejestracji": rejestracja, "aktywny": rnd.random() > 0.03,
                # cechy ukryte (tylko do symulacji)
                "_miasto": self.miasto_id[miasto],
                "_dziedziny": rnd.sample(dziedziny, rnd.choice([1, 1, 2])),
                "_aktywnosc": rnd.lognormvariate(0, 0.9),
                "_surowosc": rnd.gauss(0, 0.5),
            })
        # unikalne numery kart
        karty = set()
        for c in self.czytelnicy:
            while c["numer_karty"] in karty:
                c["numer_karty"] = f"{c['numer_karty'][:2]}{rnd.randint(0, 99_999_999):08d}"
            karty.add(c["numer_karty"])
        adres_id = 1
        for c in self.czytelnicy:
            self.adresy.append({"adres_id": adres_id, "czytelnik_id": c["czytelnik_id"], "rodzaj": "zamieszkania",
                                "ulica": fake.street_address(), "kod_pocztowy": fake.postcode(),
                                "miasto_id": c["_miasto"]})
            adres_id += 1
            if rnd.random() < 0.15:
                self.adresy.append({"adres_id": adres_id, "czytelnik_id": c["czytelnik_id"],
                                    "rodzaj": "korespondencyjny", "ulica": fake.street_address(),
                                    "kod_pocztowy": fake.postcode(), "miasto_id": self.miasto_id["Kraków"]})
                adres_id += 1

    # ------------------------------------------------------ autorzy i publikacje
    def generuj_autorow(self, n: int = 240):
        dziedziny = list(S.DZIEDZINY)
        for i in range(1, n + 1):
            plec_m = rnd.random() < 0.5
            dz = dziedziny[(i - 1) % len(dziedziny)]
            self.autorzy.append({
                "autor_id": i,
                "imie": fake.first_name_male() if plec_m else fake.first_name_female(),
                "nazwisko": fake.last_name_male() if plec_m else fake.last_name_female(),
                "afiliacja": S.WYDZIALY[dziedziny.index(dz)],
                "_dziedzina": dz,
            })
        self.autorzy_dziedziny = defaultdict(list)
        for a in self.autorzy:
            self.autorzy_dziedziny[a["_dziedzina"]].append(a)

    def _tytul(self, typ: str, dz: str, temat: str, rok: int, jezyk: str) -> str:
        if typ == "czasopismo":
            return f"{rnd.choice(S.CZASOPISMA[dz])} – rocznik {rok}"
        if jezyk == "en":
            return f"{wielka(S.DZIEDZINY_EN[dz])}: {rnd.choice(S.FRAZY_EN)} ({temat})"
        return rnd.choice(S.SZABLONY_TYTULOW[typ]).format(T=wielka(temat), t=temat)

    def _parametry(self, typ: str, dz: str, temat: str, rok: int, pid: int) -> dict:
        if typ == "ksiazka":
            rozdzialy = rnd.sample(S.DZIEDZINY[dz], k=min(len(S.DZIEDZINY[dz]), rnd.randint(3, 6)))
            strona, spis = 1, []
            for nr, r in enumerate(rozdzialy, 1):
                spis.append({"nr": nr, "tytul": wielka(r), "strona": strona})
                strona += rnd.randint(20, 90)
            return {"isbn": fake.isbn13(), "wydawnictwo": rnd.choice(S.WYDAWNICTWA),
                    "miejsce_wydania": rnd.choice(S.MIEJSCA_WYDANIA), "liczba_stron": strona + rnd.randint(5, 40),
                    "oprawa": rnd.choice(["miekka", "miekka", "twarda"]), "wydanie": rnd.choice([1, 1, 1, 2, 2, 3, 4]),
                    "spis_tresci": spis}
        if typ == "artykul":
            oa = rnd.random() < 0.45
            od = rnd.randint(1, 300)
            p = {"doi": f"10.5555/bh.{rok}.{pid:05d}",
                 "czasopismo": {"tytul": rnd.choice(S.CZASOPISMA[dz]), "issn": f"{rnd.randint(1000, 9999)}-{rnd.randint(1000, 9999)}",
                                "punkty": rnd.choice([20, 40, 70, 100, 140, 200])},
                 "tom": rok - 1990, "numer": rnd.randint(1, 4), "strony": {"od": od, "do": od + rnd.randint(8, 30)},
                 "recenzowany": rnd.random() < 0.85, "open_access": oa}
            if oa:
                p["licencja"] = "CC BY 4.0"
            return p
        if typ == "ebook":
            formaty = rnd.sample(["PDF", "EPUB", "MOBI"], k=rnd.randint(1, 3))
            lic = rnd.choice(["kampusowa", "kampusowa", "jednostanowiskowa", "otwarta"])
            return {"isbn": fake.isbn13(),
                    "formaty": [{"format": f, "rozmiar_mb": round(rnd.uniform(1.5, 45), 1)} for f in formaty],
                    "drm": lic != "otwarta" and rnd.random() < 0.6,
                    "licencja": {"typ": lic, "max_jednoczesnych": {"kampusowa": 10, "jednostanowiskowa": 1, "otwarta": 999}[lic]},
                    "url_dostepu": f"https://ebooki.bibliohub.example/{pid}", "wymaga_vpn": lic == "kampusowa"}
        # czasopismo (rocznik)
        czest = rnd.choice(["miesiecznik", "kwartalnik", "kwartalnik", "polrocznik"])
        n_num = {"miesiecznik": 12, "kwartalnik": 4, "polrocznik": 2}[czest]
        return {"issn": f"{rnd.randint(1000, 9999)}-{rnd.randint(1000, 9999)}",
                "wydawca": rnd.choice(S.WYDAWNICTWA), "czestotliwosc": czest,
                "punkty_ministerialne": rnd.choice([20, 40, 70, 100, 140]),
                "numery": [{"numer": k, "artykulow": rnd.randint(5, 14),
                            "temat_przewodni": wielka(rnd.choice(S.DZIEDZINY[dz]))} for k in range(1, n_num + 1)]}

    def generuj_publikacje(self):
        typy, wagi = ["ksiazka", "artykul", "ebook", "czasopismo"], [45, 25, 15, 15]
        dziedziny = list(S.DZIEDZINY)
        for pid in range(1, self.n_publikacji + 1):
            typ = rnd.choices(typy, wagi)[0]
            dz = rnd.choice(dziedziny)
            dz_wszystkie = [dz] + ([rnd.choice([d for d in dziedziny if d != dz])] if rnd.random() < 0.2 else [])
            temat = rnd.choice(S.DZIEDZINY[dz])
            rok = {"ksiazka": rnd.randint(1995, 2026), "artykul": rnd.randint(2010, 2026),
                   "ebook": rnd.randint(2012, 2026), "czasopismo": rnd.randint(2015, 2025)}[typ]
            rok = min(rok, DZIS.year)
            jezyk = "en" if typ == "artykul" and rnd.random() < 0.3 else "pl"
            pula = self.autorzy_dziedziny[dz]
            if typ == "czasopismo":
                autorzy = [{**self._autor_mongo(rnd.choice(pula)), "rola": "redaktor"}]
            else:
                n_aut = rnd.choices([1, 2, 3, 4], [35, 35, 20, 10])[0]
                autorzy = [{**self._autor_mongo(a), "rola": "autor"} for a in rnd.sample(pula, n_aut)]
            slowa = list({temat, *rnd.sample(S.DZIEDZINY[dz], k=2), dz})
            wartosc = {"ksiazka": (40, 250), "czasopismo": (25, 90), "artykul": (15, 60), "ebook": (30, 150)}[typ]
            self.publikacje.append({
                "publikacja_id": pid, "typ": typ, "tytul": self._tytul(typ, dz, temat, rok, jezyk),
                "rok_wydania": rok, "wartosc": round(rnd.uniform(*wartosc), 2),
                "jezyk": jezyk, "autorzy": autorzy, "dziedziny": dz_wszystkie, "slowa_kluczowe": slowa,
                "temat": temat,
                "parametry": self._parametry(typ, dz, temat, rok, pid),
                "_jakosc": min(5.0, max(1.5, rnd.gauss(3.9, 0.6))),
                "_popularnosc": rnd.paretovariate(1.6),
            })
        self.pub_wg_id = {p["publikacja_id"]: p for p in self.publikacje}
        # cytowania: publikacja cytuje starsze, głównie z tej samej dziedziny,
        # częściej te popularne (preferential attachment)
        wg_dziedziny = defaultdict(list)
        for p in self.publikacje:
            wg_dziedziny[p["dziedziny"][0]].append(p)
        pary = set()
        for p in self.publikacje:
            if p["typ"] == "czasopismo":
                continue
            n = rnd.randint(0, 8 if p["typ"] == "artykul" else 5)
            for _ in range(n):
                pula = wg_dziedziny[p["dziedziny"][0]] if rnd.random() < 0.8 else self.publikacje
                kandydaci = [q for q in pula if q["rok_wydania"] <= p["rok_wydania"] and q is not p and q["typ"] != "czasopismo"]
                if not kandydaci:
                    continue
                q = rnd.choices(kandydaci, [c["_popularnosc"] for c in kandydaci])[0]
                pary.add((p["publikacja_id"], q["publikacja_id"]))
        self.cytowania = [{"z": a, "do": b} for a, b in sorted(pary)]

    @staticmethod
    def _autor_mongo(a: dict) -> dict:
        return {"autor_id": a["autor_id"], "imie": a["imie"], "nazwisko": a["nazwisko"], "afiliacja": a["afiliacja"]}

    # ------------------------------------------------------------- egzemplarze
    def generuj_egzemplarze(self):
        wagi_filii = [f["_waga"] for f in self.filie]
        eid = 1
        for p in self.publikacje:
            if p["typ"] not in ("ksiazka", "czasopismo"):
                continue
            n = max(1, min(10, int(1 + p["_popularnosc"] * 2 + rnd.random() * 3)))
            for _ in range(n):
                f = rnd.choices(self.filie, wagi_filii)[0]
                najwczesniej = max(date(p["rok_wydania"], 1, 1), date(2005, 1, 1))
                nabycie = losowa_data(najwczesniej, max(najwczesniej, DZIS - timedelta(days=60)))
                self.egzemplarze.append({
                    "egzemplarz_id": eid, "publikacja_id": p["publikacja_id"], "filia_id": f["filia_id"],
                    "numer_inwentarzowy": f"INW-{f['filia_id']:02d}-{eid:06d}",
                    "stan_techniczny": "nowy" if (DZIS - nabycie).days < 365 else rnd.choices(["dobry", "zuzyty"], [75, 25])[0],
                    "status": "dostepny", "data_nabycia": nabycie,
                })
                eid += 1
        self.egz_wg_filii = defaultdict(lambda: defaultdict(list))   # filia -> publikacja -> [egz]
        for e in self.egzemplarze:
            self.egz_wg_filii[e["filia_id"]][e["publikacja_id"]].append(e)
        self.egz_wg_id = {e["egzemplarz_id"]: e for e in self.egzemplarze}

    # --------------------------------------------- symulacja wypożyczeń (2 lata)
    def symuluj_wypozyczenia(self):
        start = DZIS - timedelta(days=DNI_SYMULACJI)
        wolny_od = {e["egzemplarz_id"]: e["data_nabycia"] for e in self.egzemplarze}
        aktywne = defaultdict(int)            # czytelnik -> liczba aktywnych pozycji na dziś
        rez_id = wyp_id = poz_id = kara_id = plat_id = 1
        czyt = self.czytelnicy
        wagi_czyt = [c["_aktywnosc"] for c in czyt]
        pub_wg_dz = defaultdict(list)
        for p in self.publikacje:
            if p["typ"] in ("ksiazka", "czasopismo"):
                for dz in p["dziedziny"]:
                    pub_wg_dz[dz].append(p)
        fizyczne = [p for p in self.publikacje if p["typ"] in ("ksiazka", "czasopismo")]

        def dodaj_kare(rez, powod, kwota, kiedy):
            nonlocal kara_id, plat_id
            k = {"kara_id": kara_id, "rezerwacja_id": rez["rezerwacja_id"], "czytelnik_id": rez["czytelnik_id"],
                 "powod": powod, "kwota": round(kwota, 2), "data_naliczenia": kiedy}
            self.kary.append(k)
            kara_id += 1
            los = rnd.random()
            if los < 0.75:
                zaplata = kiedy
            elif los < 0.87:
                zaplata = kiedy + timedelta(days=rnd.randint(1, 25))
            else:
                zaplata = None
            if zaplata and zaplata < DZIS:
                self.platnosci.append({"platnosc_id": plat_id, "czytelnik_id": rez["czytelnik_id"], "wypozyczenie_id": None,
                                       "kara_id": k["kara_id"], "kwota": k["kwota"],
                                       "metoda": rnd.choice(["gotowka", "karta", "blik", "blik"]),
                                       "data_platnosci": dt(zaplata)})
                plat_id += 1

        d = start
        while d < DZIS:
            if d.weekday() == 6:                      # niedziela – biblioteka zamknięta
                d += timedelta(days=1)
                continue
            lam = self.wizyt_dziennie * (0.45 if d.month in (7, 8) else 1.0) * (0.6 if d.weekday() == 5 else 1.0)
            n_wizyt = sum(1 for _ in range(int(lam * 3)) if rnd.random() < 1 / 3)   # ~Poisson
            for _ in range(n_wizyt):
                c = rnd.choices(czyt, wagi_czyt)[0]
                if c["data_rejestracji"] > d:
                    continue
                typ = TYPY_CZYT[c["typ"]]
                if rnd.random() < 0.85:
                    pula_filii = self.filie_najblizszego_miasta[c["_miasto"]]
                    filia = rnd.choices(pula_filii, [f["_waga"] for f in pula_filii])[0]
                else:
                    filia = rnd.choice(self.filie)
                ile = rnd.choices([1, 2, 3], [60, 25, 15])[0]
                pozycje_wizyty = []
                for _ in range(ile * 4):              # kilka prób znalezienia wolnej pozycji
                    if len(pozycje_wizyty) >= ile:
                        break
                    pula = pub_wg_dz[rnd.choice(c["_dziedziny"])] if rnd.random() < 0.75 else fizyczne
                    if not pula:
                        continue
                    p = rnd.choices(pula, [q["_popularnosc"] for q in pula])[0]
                    wolne = [e for e in self.egz_wg_filii[filia["filia_id"]].get(p["publikacja_id"], [])
                             if wolny_od[e["egzemplarz_id"]] <= d
                             and e["egzemplarz_id"] not in [x[0]["egzemplarz_id"] for x in pozycje_wizyty]]
                    if not wolne:
                        continue
                    e = rnd.choice(wolne)
                    data_do = d + timedelta(days=typ[1])
                    if rnd.random() < 0.15:           # spóźnienie
                        zwrot = data_do + timedelta(days=min(60, int(rnd.expovariate(1 / 10)) + 1))
                    else:
                        zwrot = d + timedelta(days=rnd.randint(min(3, typ[1]), typ[1]))
                    if not c["aktywny"] and zwrot >= DZIS:
                        zwrot = DZIS - timedelta(days=1)
                        if zwrot < d:
                            continue
                    biezace = zwrot >= DZIS
                    if biezace and aktywne[c["czytelnik_id"]] >= typ[2]:
                        continue
                    pozycje_wizyty.append((e, data_do, zwrot, biezace))
                    wolny_od[e["egzemplarz_id"]] = NIESKONCZONOSC if biezace else zwrot + timedelta(days=1)
                    if biezace:
                        aktywne[c["czytelnik_id"]] += 1
                if not pozycje_wizyty:
                    continue
                chwila = dt(d)
                wyp = {"wypozyczenie_id": wyp_id, "czytelnik_id": c["czytelnik_id"], "filia_id": filia["filia_id"],
                       "data_wypozyczenia": chwila}
                self.wypozyczenia.append(wyp)
                wyp_id += 1
                for e, data_do, zwrot, biezace in pozycje_wizyty:
                    rez = {"rezerwacja_id": rez_id, "egzemplarz_id": e["egzemplarz_id"], "czytelnik_id": c["czytelnik_id"],
                           "data_od": d, "data_do": data_do, "status": "wypozyczona" if biezace else "zwrocona",
                           "data_zwrotu": None if biezace else zwrot, "utworzono": chwila}
                    self.rezerwacje.append(rez)
                    rez_id += 1
                    self.pozycje.append({"pozycja_id": poz_id, "wypozyczenie_id": wyp["wypozyczenie_id"],
                                         "czytelnik_id": c["czytelnik_id"], "rezerwacja_id": rez["rezerwacja_id"],
                                         "kaucja": typ[3]})
                    poz_id += 1
                    if biezace:
                        continue
                    if zwrot > data_do:
                        dodaj_kare(rez, "przetrzymanie", (zwrot - data_do).days * STAWKA_KARY, zwrot)
                    los = rnd.random()
                    if los < 0.004:                   # zagubienie
                        dodaj_kare(rez, "zagubienie", self.pub_wg_id[e["publikacja_id"]]["wartosc"], zwrot)
                        e["status"] = "wycofany"
                        wolny_od[e["egzemplarz_id"]] = NIESKONCZONOSC
                    elif los < 0.015:                 # uszkodzenie
                        dodaj_kare(rez, "uszkodzenie", self.pub_wg_id[e["publikacja_id"]]["wartosc"] * 0.30, zwrot)
                        e["stan_techniczny"] = "uszkodzony"
                    elif los < 0.06 and e["stan_techniczny"] in ("nowy", "dobry"):
                        e["stan_techniczny"] = "dobry" if e["stan_techniczny"] == "nowy" else "zuzyty"
                if typ[3] > 0:
                    self.platnosci.append({"platnosc_id": plat_id, "czytelnik_id": c["czytelnik_id"],
                                           "wypozyczenie_id": wyp["wypozyczenie_id"], "kara_id": None,
                                           "kwota": round(typ[3] * len(pozycje_wizyty), 2),
                                           "metoda": rnd.choice(["gotowka", "karta", "blik"]), "data_platnosci": chwila})
                    plat_id += 1
            # sporadycznie: anulowana rezerwacja (nie zajmuje egzemplarza)
            if rnd.random() < 0.25:
                c = rnd.choice(czyt)
                e = rnd.choice(self.egzemplarze)
                if c["data_rejestracji"] <= d and e["data_nabycia"] <= d:
                    self.rezerwacje.append({"rezerwacja_id": rez_id, "egzemplarz_id": e["egzemplarz_id"],
                                            "czytelnik_id": c["czytelnik_id"], "data_od": d + timedelta(days=2),
                                            "data_do": d + timedelta(days=16), "status": "anulowana",
                                            "data_zwrotu": None, "utworzono": dt(d)})
                    rez_id += 1
            d += timedelta(days=1)

        # ---- rezerwacje oczekujące (przyszłe i "do odbioru dziś")
        bież_do = {}       # egzemplarz -> data_do bieżącego wypożyczenia
        for r in self.rezerwacje:
            if r["status"] == "wypozyczona":
                bież_do[r["egzemplarz_id"]] = r["data_do"]
        zajete_przyszle = defaultdict(list)
        utworzone = 0
        proby = 0
        while utworzone < max(60, self.n_czytelnikow // 2) and proby < 5000:
            proby += 1
            c = rnd.choices(czyt, wagi_czyt)[0]
            typ = TYPY_CZYT[c["typ"]]
            if not c["aktywny"] or aktywne[c["czytelnik_id"]] >= typ[2]:
                continue
            filia = self.najblizsze_filie[c["_miasto"]][0]
            pula = pub_wg_dz[rnd.choice(c["_dziedziny"])]
            p = rnd.choices(pula, [q["_popularnosc"] for q in pula])[0]
            kandydaci = [e for e in self.egz_wg_filii[filia["filia_id"]].get(p["publikacja_id"], []) if e["status"] != "wycofany"]
            if not kandydaci:
                continue
            e = rnd.choice(kandydaci)
            od = DZIS + timedelta(days=rnd.randint(-2, 25))
            do = od + timedelta(days=rnd.randint(7, typ[1]))
            koniec_wyp = bież_do.get(e["egzemplarz_id"])
            if koniec_wyp is not None and (koniec_wyp >= od or koniec_wyp < DZIS):
                continue      # egzemplarz wypożyczony w tym terminie lub przetrzymany
            if od <= DZIS and e["egzemplarz_id"] in bież_do:
                continue
            if any(not (do < a or od > b) for a, b in zajete_przyszle[e["egzemplarz_id"]]):
                continue
            zajete_przyszle[e["egzemplarz_id"]].append((od, do))
            aktywne[c["czytelnik_id"]] += 1
            self.rezerwacje.append({"rezerwacja_id": rez_id, "egzemplarz_id": e["egzemplarz_id"],
                                    "czytelnik_id": c["czytelnik_id"], "data_od": od, "data_do": do,
                                    "status": "zarezerwowana", "data_zwrotu": None,
                                    "utworzono": dt(DZIS - timedelta(days=rnd.randint(0, 10)))})
            rez_id += 1
            utworzone += 1

    # ------------------------------------------------------------ recenzje
    def generuj_recenzje(self):
        pary = set()
        for r in self.rezerwacje:
            if r["status"] == "zwrocona" and rnd.random() < 0.22:
                pid = self.egz_wg_id[r["egzemplarz_id"]]["publikacja_id"]
                pary.add((r["czytelnik_id"], pid, r["data_zwrotu"]))
        # recenzje e-booków i artykułów (dostępnych online)
        online = [p for p in self.publikacje if p["typ"] in ("ebook", "artykul")]
        for _ in range(len(online) * 6):
            c = rnd.choices(self.czytelnicy, [x["_aktywnosc"] for x in self.czytelnicy])[0]
            pasujace = [p for p in online if set(p["dziedziny"]) & set(c["_dziedziny"])] or online
            p = rnd.choices(pasujace, [q["_popularnosc"] for q in pasujace])[0]
            pary.add((c["czytelnik_id"], p["publikacja_id"],
                      losowa_data(max(c["data_rejestracji"], DZIS - timedelta(days=600)), DZIS - timedelta(days=1))))
        juz = set()
        czyt = {c["czytelnik_id"]: c for c in self.czytelnicy}
        for cid, pid, kiedy in sorted(pary, key=lambda x: (x[2], x[0], x[1])):
            if (cid, pid) in juz:
                continue
            juz.add((cid, pid))
            ocena = int(round(min(5, max(1, rnd.gauss(self.pub_wg_id[pid]["_jakosc"] + czyt[cid]["_surowosc"], 0.8)))))
            tresc = " ".join(rnd.sample(S.TRESCI_RECENZJI[ocena], k=min(2, len(S.TRESCI_RECENZJI[ocena]))))
            data_rec = min(DZIS - timedelta(days=1), kiedy + timedelta(days=rnd.randint(0, 10)))
            self.recenzje.append({"czytelnik_id": cid, "publikacja_id": pid, "ocena": ocena, "tresc": tresc,
                                  "data": dt(data_rec), "przydatna": int(rnd.expovariate(1 / 3))})

    # ------------------------------------------------------------ zdarzenia
    def generuj_zdarzenia(self):
        od = DZIS - timedelta(days=DNI_ZDARZEN)
        # zdarzenia biznesowe odtworzone z SQL (ostatnie 85 dni)
        for r in self.rezerwacje:
            pid = self.egz_wg_id[r["egzemplarz_id"]]["publikacja_id"]
            if r["status"] in ("wypozyczona", "zwrocona") and r["data_od"] >= od:
                self.zdarzenia.append({"typ": "wypozyczenie", "ts": dt(r["data_od"]), "czytelnik_id": r["czytelnik_id"],
                                       "publikacja_id": pid, "zrodlo": "generator",
                                       "dane": {"rezerwacja_id": r["rezerwacja_id"]}})
            if r["status"] == "zwrocona" and r["data_zwrotu"] >= od and r["data_zwrotu"] < DZIS:
                self.zdarzenia.append({"typ": "zwrot", "ts": dt(r["data_zwrotu"]), "czytelnik_id": r["czytelnik_id"],
                                       "publikacja_id": pid, "zrodlo": "generator",
                                       "dane": {"rezerwacja_id": r["rezerwacja_id"]}})
            if r["status"] == "zarezerwowana":
                self.zdarzenia.append({"typ": "rezerwacja", "ts": r["utworzono"], "czytelnik_id": r["czytelnik_id"],
                                       "publikacja_id": pid, "zrodlo": "generator",
                                       "dane": {"rezerwacja_id": r["rezerwacja_id"]}})
        # sesje w katalogu online: wyszukiwanie -> wyświetlenia -> koszyk
        pub_wg_dz = defaultdict(list)
        for p in self.publikacje:
            for dz in p["dziedziny"]:
                pub_wg_dz[dz].append(p)
        tygodnie = DNI_ZDARZEN // 7 + 1
        modne = {t: rnd.sample([x for v in S.DZIEDZINY.values() for x in v], 4) for t in range(tygodnie + 1)}
        for s in range(self.n_sesji):
            c = rnd.choices(self.czytelnicy, [x["_aktywnosc"] for x in self.czytelnicy])[0]
            anonim = rnd.random() < 0.1
            cid = None if anonim else c["czytelnik_id"]
            ts = datetime.combine(losowa_data(od, DZIS - timedelta(days=1)), dtime(rnd.randint(7, 23), rnd.randint(0, 59)),
                                  tzinfo=timezone.utc)
            dz = rnd.choice(c["_dziedziny"])
            pula = pub_wg_dz[dz]
            sesja = f"s{s:06d}"
            if rnd.random() < 0.55:
                tydzien = (ts.date() - od).days // 7
                if rnd.random() < 0.35:
                    fraza = rnd.choice(modne[tydzien])
                else:
                    fraza = rnd.choice(S.DZIEDZINY[dz] + [dz])
                self.zdarzenia.append({"typ": "wyszukiwanie", "ts": ts, "czytelnik_id": cid, "fraza": fraza,
                                       "sesja": sesja, "zrodlo": "web",
                                       "dane": {"wynikow": rnd.randint(0, 40)}})
                trafione = [p for p in self.publikacje if fraza in p["slowa_kluczowe"] or fraza in p["tytul"].lower()]
                if trafione:
                    pula = trafione
                ts += timedelta(seconds=rnd.randint(5, 60))
            for p in rnd.choices(pula, [q["_popularnosc"] for q in pula], k=rnd.randint(1, 5)):
                self.zdarzenia.append({"typ": "wyswietlenie", "ts": ts, "czytelnik_id": cid,
                                       "publikacja_id": p["publikacja_id"], "sesja": sesja,
                                       "zrodlo": rnd.choice(["web", "web", "app"])})
                ts += timedelta(seconds=rnd.randint(10, 240))
                szansa = {"ksiazka": 0.30, "czasopismo": 0.18, "ebook": 0.12, "artykul": 0.08}[p["typ"]]
                if cid and rnd.random() < szansa:
                    self.zdarzenia.append({"typ": "dodanie_do_koszyka", "ts": ts, "czytelnik_id": cid,
                                           "publikacja_id": p["publikacja_id"], "sesja": sesja, "zrodlo": "web"})
                    ts += timedelta(seconds=rnd.randint(5, 60))
        self.zdarzenia.sort(key=lambda z: z["ts"])

    def generuj(self):
        t0 = time.time()
        self.generuj_geografie()
        self.generuj_czytelnikow()
        self.generuj_autorow()
        self.generuj_publikacje()
        self.generuj_egzemplarze()
        self.symuluj_wypozyczenia()
        self.generuj_recenzje()
        self.generuj_zdarzenia()
        print(f"  wygenerowano w {time.time() - t0:.1f} s: {len(self.czytelnicy)} czytelników, "
              f"{len(self.publikacje)} publikacji, {len(self.egzemplarze)} egzemplarzy, "
              f"{len(self.rezerwacje)} rezerwacji/wypożyczeń, {len(self.wypozyczenia)} wypożyczeń, "
              f"{len(self.kary)} kar, {len(self.platnosci)} płatności, {len(self.recenzje)} recenzji, "
              f"{len(self.zdarzenia)} zdarzeń, {len(self.cytowania)} cytowań")


# =============================================================================
# 2. Ładowanie do PostgreSQL
# =============================================================================
TABELE_SQL = [
    ("miasta", ["miasto_id", "nazwa", "wojewodztwo"], "miasta"),
    ("filie", ["filia_id", "nazwa", "miasto_id", "ulica", "kod_pocztowy"], "filie"),
    ("czytelnicy", ["czytelnik_id", "numer_karty", "imie", "nazwisko", "email", "telefon", "typ",
                    "data_rejestracji", "aktywny"], "czytelnicy"),
    ("adresy", ["adres_id", "czytelnik_id", "rodzaj", "ulica", "kod_pocztowy", "miasto_id"], "adresy"),
    ("publikacje", ["publikacja_id", "tytul", "typ", "rok_wydania", "wartosc"], "publikacje"),
    ("egzemplarze", ["egzemplarz_id", "publikacja_id", "filia_id", "numer_inwentarzowy", "stan_techniczny",
                     "status", "data_nabycia"], "egzemplarze"),
    ("rezerwacje", ["rezerwacja_id", "egzemplarz_id", "czytelnik_id", "data_od", "data_do", "status",
                    "data_zwrotu", "utworzono"], "rezerwacje"),
    ("wypozyczenia", ["wypozyczenie_id", "czytelnik_id", "filia_id", "data_wypozyczenia"], "wypozyczenia"),
    ("pozycje_wypozyczen", ["pozycja_id", "wypozyczenie_id", "czytelnik_id", "rezerwacja_id", "kaucja"], "pozycje"),
    ("kary", ["kara_id", "rezerwacja_id", "czytelnik_id", "powod", "kwota", "data_naliczenia"], "kary"),
    ("platnosci", ["platnosc_id", "czytelnik_id", "wypozyczenie_id", "kara_id", "kwota", "metoda",
                   "data_platnosci"], "platnosci"),
]
ID_TABEL = {"miasta": "miasto_id", "filie": "filia_id", "czytelnicy": "czytelnik_id", "adresy": "adres_id",
            "publikacje": "publikacja_id", "egzemplarze": "egzemplarz_id", "rezerwacje": "rezerwacja_id",
            "wypozyczenia": "wypozyczenie_id", "pozycje_wypozyczen": "pozycja_id", "kary": "kara_id",
            "platnosci": "platnosc_id"}


def zaladuj_postgres(dane: Dane):
    t0 = time.time()
    with pg_connect() as conn:
        with conn.transaction():
            puste = conn.execute("SELECT NOT EXISTS (SELECT 1 FROM czytelnicy) AS puste").fetchone()["puste"]
            if not puste:
                raise SystemExit("Baza SQL zawiera już dane – uruchom najpierw: python -m scripts.setup_bazy --reset")
            # outbox wyłączony: MongoDB i Neo4j zasilamy bezpośrednio z generatora
            conn.execute("SET LOCAL bibliohub.bulk_load = 'on'")
            # egzemplarze wstawiamy jako 'dostepny' – status 'wypozyczony' ustawi wyzwalacz
            wycofane = [e["egzemplarz_id"] for e in dane.egzemplarze if e["status"] == "wycofany"]
            for tabela, kolumny, atrybut in TABELE_SQL:
                wiersze = getattr(dane, atrybut)
                with conn.cursor().copy(f"COPY {tabela} ({', '.join(kolumny)}) FROM STDIN") as cp:
                    for w in wiersze:
                        if tabela == "egzemplarze":
                            w = {**w, "status": "dostepny"}
                        cp.write_row([w[k] for k in kolumny])
            if wycofane:
                conn.execute("UPDATE egzemplarze SET status = 'wycofany' WHERE egzemplarz_id = ANY(%s)", (wycofane,))
            for tabela, kol in ID_TABEL.items():
                conn.execute(f"SELECT setval(pg_get_serial_sequence('{tabela}', '{kol}'), "
                             f"(SELECT coalesce(max({kol}), 1) FROM {tabela}))")
        conn.execute("ANALYZE")
    print(f"  PostgreSQL załadowany ({time.time() - t0:.1f} s)")


# =============================================================================
# 3. Ładowanie do MongoDB
# =============================================================================
def zaladuj_mongo(dane: Dane):
    t0 = time.time()
    db = mongo_db()
    for kol in ("publikacje", "recenzje", "zdarzenia"):
        if db[kol].estimated_document_count():
            db[kol].delete_many({})
    teraz = datetime.now(timezone.utc)
    dokumenty = []
    for p in dane.publikacje:
        doc = {"sql_id": p["publikacja_id"], "typ": p["typ"], "tytul": p["tytul"], "rok_wydania": p["rok_wydania"],
               "jezyk": p["jezyk"], "autorzy": p["autorzy"], "dziedziny": p["dziedziny"],
               "slowa_kluczowe": p["slowa_kluczowe"],
               "opis": f"{wielka(p['temat'])} – publikacja z dziedziny: {', '.join(p['dziedziny'])}. "
                       f"Omawia zagadnienia: {', '.join(p['slowa_kluczowe'])}.",
               "parametry": p["parametry"], "utworzono": teraz, "zaktualizowano": teraz}
        if p["typ"] in ("ksiazka", "ebook", "czasopismo"):
            doc["zdjecia"] = [{"url": f"https://okladki.bibliohub.example/{p['publikacja_id']}/{i}.jpg",
                               "opis": opis, "glowne": i == 1}
                              for i, opis in enumerate(["okładka", "tył okładki"][:rnd.randint(1, 2)], 1)]
        dokumenty.append(doc)
    db.publikacje.insert_many(dokumenty, ordered=False)
    db.recenzje.insert_many(dane.recenzje, ordered=False)
    for i in range(0, len(dane.zdarzenia), 5000):
        db.zdarzenia.insert_many(dane.zdarzenia[i:i + 5000], ordered=False)
    odswiez_statystyki()
    print(f"  MongoDB załadowany ({time.time() - t0:.1f} s)")


# =============================================================================
# 4. Ładowanie do Neo4j (MERGE – idempotentnie)
# =============================================================================
CYPHER_LADOWANIE = [
    ("miasta", """UNWIND $wiersze AS w
                  MERGE (m:Miasto {miasto_id: w.miasto_id}) SET m.nazwa = w.nazwa, m.wojewodztwo = w.wojewodztwo"""),
    ("polaczenia", """UNWIND $wiersze AS w
                      MATCH (a:Miasto {miasto_id: w.z}), (b:Miasto {miasto_id: w.do})
                      MERGE (a)-[r:POLACZENIE]->(b) SET r.km = w.km"""),
    ("filie", """UNWIND $wiersze AS w
                 MERGE (f:Filia {filia_id: w.filia_id}) SET f.nazwa = w.nazwa
                 WITH f, w MATCH (m:Miasto {miasto_id: w.miasto_id}) MERGE (f)-[:W_MIESCIE]->(m)"""),
    ("kategorie", """UNWIND $wiersze AS w MERGE (:Kategoria {nazwa: w.nazwa})"""),
    ("autorzy", """UNWIND $wiersze AS w
                   MERGE (a:Autor {autor_id: w.autor_id})
                   SET a.imie = w.imie, a.nazwisko = w.nazwisko, a.afiliacja = w.afiliacja"""),
    ("publikacje", """UNWIND $wiersze AS w
                      MERGE (p:Publikacja {publikacja_id: w.publikacja_id})
                      SET p.tytul = w.tytul, p.typ = w.typ, p.rok = w.rok_wydania
                      WITH p, w
                      UNWIND w.dziedziny AS dz
                      MATCH (k:Kategoria {nazwa: dz})
                      MERGE (p)-[:NALEZY_DO]->(k)"""),
    ("autorstwo", """UNWIND $wiersze AS w
                     MATCH (a:Autor {autor_id: w.autor_id}), (p:Publikacja {publikacja_id: w.publikacja_id})
                     MERGE (a)-[r:NAPISAL]->(p) SET r.kolejnosc = w.kolejnosc, r.rola = w.rola"""),
    ("cytowania", """UNWIND $wiersze AS w
                     MATCH (a:Publikacja {publikacja_id: w.z}), (b:Publikacja {publikacja_id: w.do})
                     MERGE (a)-[:CYTUJE]->(b)"""),
    ("czytelnicy", """UNWIND $wiersze AS w
                      MERGE (c:Czytelnik {czytelnik_id: w.czytelnik_id})
                      SET c.imie = w.imie, c.nazwisko = w.nazwisko, c.typ = w.typ
                      WITH c, w MATCH (m:Miasto {miasto_id: w.miasto_id})
                      MERGE (c)-[:MIESZKA_W]->(m)"""),
    ("zasoby", """UNWIND $wiersze AS w
                  MATCH (f:Filia {filia_id: w.filia_id}), (p:Publikacja {publikacja_id: w.publikacja_id})
                  MERGE (f)-[r:POSIADA]->(p) SET r.liczba_egz = w.liczba_egz"""),
    ("wypozyczenia", """UNWIND $wiersze AS w
                        MATCH (c:Czytelnik {czytelnik_id: w.czytelnik_id}), (p:Publikacja {publikacja_id: w.publikacja_id})
                        MERGE (c)-[r:WYPOZYCZYL {rezerwacja_id: w.rezerwacja_id}]->(p)
                        SET r.data = w.data, r.dni = w.dni, r.zwrocono = w.zwrocono"""),
    ("rezerwacje", """UNWIND $wiersze AS w
                      MATCH (c:Czytelnik {czytelnik_id: w.czytelnik_id}), (p:Publikacja {publikacja_id: w.publikacja_id})
                      MERGE (c)-[r:ZAREZERWOWAL {rezerwacja_id: w.rezerwacja_id}]->(p)
                      SET r.data_od = w.data_od, r.data_do = w.data_do"""),
    ("oceny", """UNWIND $wiersze AS w
                 MATCH (c:Czytelnik {czytelnik_id: w.czytelnik_id}), (p:Publikacja {publikacja_id: w.publikacja_id})
                 MERGE (c)-[r:OCENIL]->(p) SET r.ocena = w.ocena, r.data = w.data"""),
]


def wiersze_neo4j(dane: Dane) -> dict:
    zamieszkanie = {a["czytelnik_id"]: a["miasto_id"] for a in dane.adresy if a["rodzaj"] == "zamieszkania"}
    zasoby = defaultdict(int)
    for e in dane.egzemplarze:
        if e["status"] != "wycofany":
            zasoby[(e["filia_id"], e["publikacja_id"])] += 1
    wyp, rez = [], []
    for r in dane.rezerwacje:
        pid = dane.egz_wg_id[r["egzemplarz_id"]]["publikacja_id"]
        if r["status"] in ("wypozyczona", "zwrocona"):
            koniec = r["data_zwrotu"] or DZIS
            wyp.append({"czytelnik_id": r["czytelnik_id"], "publikacja_id": pid, "rezerwacja_id": r["rezerwacja_id"],
                        "data": r["data_od"], "dni": (koniec - r["data_od"]).days,
                        "zwrocono": r["status"] == "zwrocona"})
        elif r["status"] == "zarezerwowana":
            rez.append({"czytelnik_id": r["czytelnik_id"], "publikacja_id": pid, "rezerwacja_id": r["rezerwacja_id"],
                        "data_od": r["data_od"], "data_do": r["data_do"]})
    return {
        "miasta": dane.miasta,
        "polaczenia": dane.polaczenia,
        "filie": [{k: f[k] for k in ("filia_id", "nazwa", "miasto_id")} for f in dane.filie],
        "kategorie": [{"nazwa": dz} for dz in S.DZIEDZINY],
        "autorzy": [{k: a[k] for k in ("autor_id", "imie", "nazwisko", "afiliacja")} for a in dane.autorzy],
        "publikacje": [{k: p[k] for k in ("publikacja_id", "tytul", "typ", "rok_wydania", "dziedziny")}
                       for p in dane.publikacje],
        "autorstwo": [{"autor_id": a["autor_id"], "publikacja_id": p["publikacja_id"], "kolejnosc": i, "rola": a["rola"]}
                      for p in dane.publikacje for i, a in enumerate(p["autorzy"], 1)],
        "cytowania": dane.cytowania,
        "czytelnicy": [{"czytelnik_id": c["czytelnik_id"], "imie": c["imie"], "nazwisko": c["nazwisko"],
                        "typ": c["typ"], "miasto_id": zamieszkanie[c["czytelnik_id"]]} for c in dane.czytelnicy],
        "zasoby": [{"filia_id": f, "publikacja_id": p, "liczba_egz": n} for (f, p), n in zasoby.items()],
        "wypozyczenia": wyp,
        "rezerwacje": rez,
        "oceny": [{"czytelnik_id": r["czytelnik_id"], "publikacja_id": r["publikacja_id"], "ocena": r["ocena"],
                   "data": r["data"].date()} for r in dane.recenzje],
    }


def zaladuj_neo4j(dane: Dane, partia: int = 2000):
    t0 = time.time()
    wszystkie = wiersze_neo4j(dane)
    with neo4j_driver().session(database=config.NEO4J_DATABASE) as s:
        for klucz, cypher in CYPHER_LADOWANIE:
            wiersze = wszystkie[klucz]
            for i in range(0, len(wiersze), partia):
                s.execute_write(lambda tx, w=wiersze[i:i + partia], q=cypher: tx.run(q, wiersze=w).consume())
    print(f"  Neo4j załadowany ({time.time() - t0:.1f} s)")


# =============================================================================
def main() -> int:
    ap = argparse.ArgumentParser(description="Generator danych BiblioHub")
    ap.add_argument("--czytelnicy", type=int, default=320)
    ap.add_argument("--publikacje", type=int, default=220)
    ap.add_argument("--wizyt-dziennie", type=float, default=10.0)
    ap.add_argument("--sesje", type=int, default=3600, help="liczba sesji w katalogu online (zdarzenia)")
    ap.add_argument("--tylko", choices=["sql", "mongo", "neo4j"], action="append",
                    help="załaduj tylko wybrane bazy (można powtórzyć)")
    args = ap.parse_args()
    print(f"Generowanie danych (dzień odniesienia: {DZIS})...")
    dane = Dane(args.czytelnicy, args.publikacje, args.wizyt_dziennie, args.sesje)
    dane.generuj()
    cele = args.tylko or ["sql", "mongo", "neo4j"]
    if "sql" in cele:
        zaladuj_postgres(dane)
    if "mongo" in cele:
        zaladuj_mongo(dane)
    if "neo4j" in cele:
        zaladuj_neo4j(dane)
    print("Gotowe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
