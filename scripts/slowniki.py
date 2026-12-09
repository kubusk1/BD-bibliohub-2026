"""Słowniki dla generatora danych testowych (wszystkie dane są fikcyjne)."""

# (nazwa, województwo)
MIASTA = [
    ("Kraków", "małopolskie"), ("Wieliczka", "małopolskie"), ("Bochnia", "małopolskie"),
    ("Tarnów", "małopolskie"), ("Myślenice", "małopolskie"), ("Nowy Targ", "małopolskie"),
    ("Zakopane", "małopolskie"), ("Nowy Sącz", "małopolskie"), ("Gorlice", "małopolskie"),
    ("Olkusz", "małopolskie"), ("Chrzanów", "małopolskie"), ("Oświęcim", "małopolskie"),
    ("Katowice", "śląskie"), ("Bielsko-Biała", "śląskie"), ("Kielce", "świętokrzyskie"),
    ("Rzeszów", "podkarpackie"),
]

# połączenia drogowe między miastami (km, wartości przybliżone)
POLACZENIA = [
    ("Kraków", "Wieliczka", 15), ("Kraków", "Bochnia", 40), ("Wieliczka", "Bochnia", 25),
    ("Bochnia", "Tarnów", 45), ("Kraków", "Myślenice", 30), ("Myślenice", "Nowy Targ", 60),
    ("Nowy Targ", "Zakopane", 22), ("Kraków", "Olkusz", 42), ("Olkusz", "Katowice", 45),
    ("Kraków", "Chrzanów", 45), ("Chrzanów", "Katowice", 35), ("Chrzanów", "Oświęcim", 20),
    ("Oświęcim", "Bielsko-Biała", 35), ("Katowice", "Bielsko-Biała", 60), ("Tarnów", "Gorlice", 45),
    ("Gorlice", "Nowy Sącz", 35), ("Tarnów", "Nowy Sącz", 60), ("Nowy Sącz", "Nowy Targ", 70),
    ("Bochnia", "Nowy Sącz", 70), ("Tarnów", "Rzeszów", 85), ("Kraków", "Kielce", 115),
    ("Olkusz", "Kielce", 100), ("Bielsko-Biała", "Myślenice", 80),
]

# (nazwa filii, miasto, ulica, kod) – wagi: ile egzemplarzy trafia do filii
FILIE = [
    ("Biblioteka Główna", "Kraków", "al. Uniwersytecka 1", "30-001", 5),
    ("Filia Nauk Ścisłych", "Kraków", "ul. Kampusowa 12", "30-348", 3),
    ("Filia Medyczna", "Kraków", "ul. Szpitalna 8", "31-024", 2),
    ("Filia Tarnów", "Tarnów", "ul. Akademicka 4", "33-100", 2),
    ("Filia Nowy Sącz", "Nowy Sącz", "ul. Uczelniana 2", "33-300", 2),
    ("Filia Oświęcim", "Oświęcim", "ul. Szkolna 15", "32-600", 1),
    ("Filia Nowy Targ", "Nowy Targ", "ul. Podhalańska 9", "34-400", 1),
    ("Filia Katowice", "Katowice", "ul. Naukowa 3", "40-001", 2),
    ("Filia Kielce", "Kielce", "ul. Świętokrzyska 21", "25-001", 1),
]

# waga miasta przy losowaniu miejsca zamieszkania czytelnika
WAGI_MIAST = {"Kraków": 40, "Wieliczka": 6, "Bochnia": 4, "Tarnów": 8, "Myślenice": 4,
              "Nowy Targ": 4, "Zakopane": 2, "Nowy Sącz": 7, "Gorlice": 2, "Olkusz": 3,
              "Chrzanów": 3, "Oświęcim": 4, "Katowice": 6, "Bielsko-Biała": 3, "Kielce": 3, "Rzeszów": 1}

DZIEDZINY = {
    "informatyka": ["bazy danych", "algorytmy i struktury danych", "sieci komputerowe", "uczenie maszynowe",
                    "systemy rozproszone", "inżynieria oprogramowania", "bezpieczeństwo systemów", "grafika komputerowa"],
    "matematyka": ["analiza matematyczna", "algebra liniowa", "rachunek prawdopodobieństwa", "statystyka matematyczna",
                   "teoria grafów", "równania różniczkowe", "matematyka dyskretna"],
    "fizyka": ["mechanika kwantowa", "termodynamika", "optyka", "fizyka ciała stałego", "astrofizyka", "elektrodynamika"],
    "chemia": ["chemia organiczna", "chemia analityczna", "chemia fizyczna", "biochemia", "kataliza"],
    "biologia": ["genetyka", "ekologia", "mikrobiologia", "biologia komórki", "ewolucjonizm"],
    "medycyna": ["anatomia", "farmakologia", "kardiologia", "neurologia", "zdrowie publiczne", "immunologia"],
    "ekonomia": ["makroekonomia", "mikroekonomia", "finanse przedsiębiorstw", "ekonometria", "rynki kapitałowe", "marketing"],
    "prawo": ["prawo cywilne", "prawo karne", "prawo administracyjne", "prawo pracy", "prawo Unii Europejskiej"],
    "historia": ["historia Polski", "historia średniowiecza", "historia gospodarcza", "historia XX wieku", "archeologia"],
    "filologia polska": ["literatura romantyzmu", "językoznawstwo", "literatura współczesna", "stylistyka", "teoria literatury"],
    "psychologia": ["psychologia poznawcza", "psychologia społeczna", "psychologia rozwojowa", "psychometria", "neuropsychologia"],
    "filozofia": ["etyka", "logika", "filozofia umysłu", "epistemologia", "historia filozofii"],
}

DZIEDZINY_EN = {
    "informatyka": "computer science", "matematyka": "mathematics", "fizyka": "physics", "chemia": "chemistry",
    "biologia": "biology", "medycyna": "medicine", "ekonomia": "economics", "prawo": "law",
    "historia": "history", "filologia polska": "Polish philology", "psychologia": "psychology", "filozofia": "philosophy",
}

SZABLONY_TYTULOW = {
    "ksiazka": ["{T}. Podręcznik akademicki", "{T} w praktyce", "{T} – teoria i zastosowania",
                "Zarys problematyki: {t}", "{T}. Wydanie rozszerzone", "Wybrane zagadnienia: {t}",
                "{T}. Ćwiczenia i zadania", "Współczesne kierunki: {t}", "{T}. Kompendium wiedzy",
                "Leksykon: {t}"],
    "artykul": ["Nowe podejście do problemu: {t}", "{T}: przegląd literatury", "Analiza porównawcza metod – {t}",
                "{T} w świetle badań empirycznych", "Uwagi o zastosowaniach: {t}", "{T}: studium przypadku",
                "Perspektywy rozwoju: {t}", "Model formalny – {t}"],
    "ebook": ["{T}. Kompendium", "{T} krok po kroku", "Repetytorium: {t}", "{T}. Przewodnik dla studentów",
              "{T} – notatki z wykładów"],
}
FRAZY_EN = ["a comparative study", "new perspectives", "an empirical analysis", "a systematic review",
            "selected open problems", "methods and applications"]

CZASOPISMA = {
    "informatyka": ["Kwartalnik Informatyczny", "Studia z Inżynierii Danych"],
    "matematyka": ["Studia Matematyczne Południa", "Zeszyty Analizy"],
    "fizyka": ["Przegląd Fizyczny", "Acta Physica Cracoviensia Fictiva"],
    "chemia": ["Chemia i Synteza", "Przegląd Chemiczny Akademicki"],
    "biologia": ["Biologia Współczesna", "Rocznik Ekologiczny"],
    "medycyna": ["Medycyna Kliniczna Południa", "Zdrowie i Społeczeństwo"],
    "ekonomia": ["Ekonomia i Rynek", "Zeszyty Finansowe"],
    "prawo": ["Przegląd Prawniczy Akademicki", "Studia Administracyjne"],
    "historia": ["Dzieje Galicji. Kwartalnik", "Dzieje i Źródła"],
    "filologia polska": ["Język i Literatura", "Pamiętnik Filologiczny Akademii"],
    "psychologia": ["Psychologia w Badaniach", "Studia Poznawcze"],
    "filozofia": ["Studia Filozoficzne Południa", "Logos i Etos"],
}

WYDAWNICTWA = ["Wydawnictwo Akademickie Wawel", "Oficyna Naukowa Kopernik", "Wydawnictwo Uczelniane BiblioHub",
               "Wydawnictwo Techniczne Orion", "Oficyna Wierchy", "Wydawnictwo Naukowe Wisła"]
MIEJSCA_WYDANIA = ["Kraków", "Warszawa", "Wrocław", "Poznań", "Katowice", "Lublin"]

WYDZIALY = ["Wydział Informatyki", "Wydział Matematyki", "Wydział Fizyki", "Wydział Chemii",
            "Wydział Biologii", "Wydział Lekarski", "Wydział Ekonomii", "Wydział Prawa",
            "Instytut Historii", "Wydział Polonistyki", "Instytut Psychologii", "Instytut Filozofii"]

TRESCI_RECENZJI = {
    5: ["Świetna pozycja, bardzo pomogła mi w przygotowaniu do egzaminu.",
        "Jasny wykład i dobrze dobrane przykłady.", "Polecam każdemu studentowi tego kierunku.",
        "Najlepsze opracowanie tematu, jakie znam.", "Rzetelne źródło, często do niego wracam."],
    4: ["Dobra książka, choć miejscami zbyt skrótowa.", "Solidne opracowanie, przydatne na zajęciach.",
        "Warto przeczytać, chociaż brakuje nowszych przykładów.", "Przystępnie napisana, polecam."],
    3: ["Poprawna, ale nic szczególnego.", "Część rozdziałów dobra, część chaotyczna.",
        "Przydatna jako uzupełnienie wykładu.", "Średnio – wolę inne opracowania."],
    2: ["Trudno się czyta, dużo literówek.", "Materiał przestarzały.", "Mało przykładów, dużo teorii bez kontekstu."],
    1: ["Nie polecam, bardzo chaotyczna.", "Szkoda czasu – większość informacji jest nieaktualna."],
}
