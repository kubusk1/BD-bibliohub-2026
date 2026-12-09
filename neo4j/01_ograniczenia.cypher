// =====================================================================
// BiblioHub – Neo4j: ograniczenia unikalności i indeksy
// Identyfikatory węzłów = identyfikatory z bazy SQL (czytelnik_id,
// publikacja_id, miasto_id, filia_id) lub z MongoDB (autor_id).
// Dzięki ograniczeniom MERGE jest szybki i nie tworzy duplikatów.
// =====================================================================
CREATE CONSTRAINT czytelnik_id IF NOT EXISTS FOR (n:Czytelnik)  REQUIRE n.czytelnik_id  IS UNIQUE;
CREATE CONSTRAINT publikacja_id IF NOT EXISTS FOR (n:Publikacja) REQUIRE n.publikacja_id IS UNIQUE;
CREATE CONSTRAINT kategoria_nazwa IF NOT EXISTS FOR (n:Kategoria) REQUIRE n.nazwa IS UNIQUE;
CREATE CONSTRAINT miasto_id IF NOT EXISTS FOR (n:Miasto)     REQUIRE n.miasto_id     IS UNIQUE;
CREATE CONSTRAINT filia_id IF NOT EXISTS FOR (n:Filia)      REQUIRE n.filia_id      IS UNIQUE;
CREATE CONSTRAINT autor_id IF NOT EXISTS FOR (n:Autor)      REQUIRE n.autor_id      IS UNIQUE;
// indeksy na właściwościach relacji – MERGE po rezerwacja_id (idempotencja synchronizacji)
CREATE INDEX wypozyczyl_rezerwacja IF NOT EXISTS FOR ()-[r:WYPOZYCZYL]-() ON (r.rezerwacja_id);
CREATE INDEX zarezerwowal_rezerwacja IF NOT EXISTS FOR ()-[r:ZAREZERWOWAL]-() ON (r.rezerwacja_id);
CREATE INDEX miasto_nazwa IF NOT EXISTS FOR (n:Miasto) ON (n.nazwa);
