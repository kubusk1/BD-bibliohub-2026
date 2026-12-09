"""Konfiguracja połączeń – wartości z pliku .env lub zmiennych środowiskowych."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _wczytaj_env(plik: Path) -> None:
    """Minimalny parser .env (bez dodatkowych zależności)."""
    if not plik.exists():
        return
    for linia in plik.read_text(encoding="utf-8").splitlines():
        linia = linia.strip()
        if not linia or linia.startswith("#") or "=" not in linia:
            continue
        klucz, wartosc = linia.split("=", 1)
        os.environ.setdefault(klucz.strip(), wartosc.strip().strip('"').strip("'"))


_wczytaj_env(ROOT / ".env")

POSTGRES_DSN = os.getenv("POSTGRES_DSN", "postgresql://bibliohub:bibliohub@127.0.0.1:5432/bibliohub")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "bibliohub")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "bibliohub123")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

# Uwaga: adres 127.0.0.1 zamiast "localhost" – na Windowsie "localhost" bywa
# najpierw tłumaczony na IPv6 (::1), gdzie połączenie z Dockerem potrafi wisieć
# do upływu limitu czasu (kilkadziesiąt sekund na każde połączenie).
TIMEOUT_POLACZENIA_S = int(os.getenv("TIMEOUT_POLACZENIA_S", "5"))

# Synchronizacja (outbox)
SYNC_INTERWAL_S = float(os.getenv("SYNC_INTERWAL_S", "2"))
SYNC_MAX_PROB = int(os.getenv("SYNC_MAX_PROB", "10"))
