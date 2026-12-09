// =====================================================================
// BiblioHub – zapytania Cypher (Neo4j 5)
// Każde zapytanie poprzedza "// name: ..." – po tej nazwie wczytuje je
// aplikacja (app/zapytania.py). W Neo4j Browser parametry ustawia się:
//   :param czytelnik_id => 12
//   :param publikacja_id => 5
//   :param koszyk => [5, 17]
//   :param limit => 10
//   :param autor_a => 1
//   :param autor_b => 50
// =====================================================================

// name: czytali_tez
// opis: Q1. "Czytelnicy, którzy wypożyczyli X, wypożyczyli też…" – ranking wg liczby wspólnych czytelników, bez pozycji, które czytelnik już ma
MATCH (x:Publikacja {publikacja_id: $publikacja_id})<-[:WYPOZYCZYL]-(inny:Czytelnik)-[:WYPOZYCZYL]->(rek:Publikacja)
WHERE rek <> x
  AND ($czytelnik_id IS NULL OR inny.czytelnik_id <> $czytelnik_id)
WITH rek, count(DISTINCT inny) AS wspolnych_czytelnikow
WHERE $czytelnik_id IS NULL
   OR NOT EXISTS { MATCH (:Czytelnik {czytelnik_id: $czytelnik_id})-[:WYPOZYCZYL|ZAREZERWOWAL]->(rek) }
RETURN rek.publikacja_id AS publikacja_id, rek.tytul AS tytul, rek.typ AS typ, wspolnych_czytelnikow
ORDER BY wspolnych_czytelnikow DESC, tytul
LIMIT $limit;

// name: powiazane_z_koszykiem
// opis: Q2. Lektury powiązane cytowaniami z pozycjami w koszyku – także pośrednio (do 2 kroków), ze średnią oceną (OPTIONAL MATCH)
MATCH (k:Publikacja) WHERE k.publikacja_id IN $koszyk
MATCH sciezka = (k)-[:CYTUJE*1..2]-(rek:Publikacja)
WHERE NOT rek.publikacja_id IN $koszyk
  AND ($czytelnik_id IS NULL
       OR NOT EXISTS { MATCH (:Czytelnik {czytelnik_id: $czytelnik_id})-[:WYPOZYCZYL]->(rek) })
WITH rek, min(length(sciezka)) AS krokow, count(DISTINCT k) AS powiazanych_z_koszyka
OPTIONAL MATCH (rek)<-[o:OCENIL]-(:Czytelnik)
WITH rek, krokow, powiazanych_z_koszyka, avg(o.ocena) AS srednia
RETURN rek.publikacja_id AS publikacja_id, rek.tytul AS tytul, rek.typ AS typ,
       krokow, powiazanych_z_koszyka, round(coalesce(srednia, 0.0), 2) AS srednia_ocena
ORDER BY krokow, powiazanych_z_koszyka DESC, srednia_ocena DESC, tytul
LIMIT $limit;

// name: podobni_czytelnicy
// opis: Q3. 5 najbardziej podobnych czytelników – współczynnik Jaccarda wspólnie wypożyczonych publikacji + zgodność ocen
MATCH (c:Czytelnik {czytelnik_id: $czytelnik_id})-[:WYPOZYCZYL]->(pc:Publikacja)
WITH c, collect(DISTINCT pc) AS moje
UNWIND moje AS p
MATCH (p)<-[:WYPOZYCZYL]-(inny:Czytelnik)
WHERE inny <> c
WITH c, moje, inny, count(DISTINCT p) AS wspolnych
MATCH (inny)-[:WYPOZYCZYL]->(pi:Publikacja)
WITH c, moje, inny, wspolnych, count(DISTINCT pi) AS jego
WITH c, inny, wspolnych, toFloat(wspolnych) / (size(moje) + jego - wspolnych) AS jaccard
OPTIONAL MATCH (c)-[o1:OCENIL]->(q:Publikacja)<-[o2:OCENIL]-(inny)
WITH inny, wspolnych, jaccard, count(q) AS wspolnie_ocenionych, avg(abs(o1.ocena - o2.ocena)) AS roznica
RETURN inny.czytelnik_id AS czytelnik_id, inny.imie + ' ' + inny.nazwisko AS czytelnik, inny.typ AS typ,
       wspolnych AS wspolnych_publikacji, round(jaccard, 3) AS jaccard,
       wspolnie_ocenionych, round(roznica, 2) AS srednia_roznica_ocen
ORDER BY jaccard DESC, wspolnych_publikacji DESC, srednia_roznica_ocen
LIMIT 5;

// name: najblizsza_filia_z_publikacja
// opis: Q4. Najbliższa filia posiadająca publikację – suma km po relacjach ścieżki (reduce), ścieżki zmiennej długości
MATCH (c:Czytelnik {czytelnik_id: $czytelnik_id})-[:MIESZKA_W]->(start:Miasto)
MATCH (f:Filia)-[pos:POSIADA]->(:Publikacja {publikacja_id: $publikacja_id})
WHERE pos.liczba_egz > 0
MATCH (f)-[:W_MIESCIE]->(cel:Miasto)
MATCH trasa = (start)-[:POLACZENIE*0..5]-(cel)
WITH f, cel, pos, trasa, reduce(km = 0, r IN relationships(trasa) | km + r.km) AS km
ORDER BY km
WITH f, cel, pos, collect({km: km, przez: [m IN nodes(trasa) | m.nazwa]})[0] AS najkrotsza
RETURN f.filia_id AS filia_id, f.nazwa AS filia, cel.nazwa AS miasto, pos.liczba_egz AS egzemplarzy,
       najkrotsza.km AS km, najkrotsza.przez AS trasa
ORDER BY km, filia_id
LIMIT $limit;

// name: filie_wg_odleglosci
// opis: Q5. Wszystkie filie uporządkowane wg odległości od miejsca zamieszkania czytelnika (dla funkcji przekrojowej z SQL)
MATCH (c:Czytelnik {czytelnik_id: $czytelnik_id})-[:MIESZKA_W]->(start:Miasto)
MATCH (f:Filia)-[:W_MIESCIE]->(cel:Miasto)
MATCH trasa = (start)-[:POLACZENIE*0..5]-(cel)
WITH start, f, cel, min(reduce(km = 0, r IN relationships(trasa) | km + r.km)) AS km
RETURN f.filia_id AS filia_id, f.nazwa AS filia, cel.nazwa AS miasto, start.nazwa AS skad, km
ORDER BY km, filia_id;

// name: rekomendacje_dla_czytelnika
// opis: Q6. Rekomendacje do profilu – filtrowanie kolaboracyjne (20 najbardziej podobnych czytelników) wzmocnione zgodnością dziedzin
MATCH (c:Czytelnik {czytelnik_id: $czytelnik_id})-[:WYPOZYCZYL]->(p:Publikacja)<-[:WYPOZYCZYL]-(inny:Czytelnik)
WHERE inny <> c
WITH c, inny, count(DISTINCT p) AS podobienstwo
ORDER BY podobienstwo DESC
LIMIT 20
MATCH (inny)-[:WYPOZYCZYL]->(rek:Publikacja)
WHERE NOT EXISTS { MATCH (c)-[:WYPOZYCZYL|ZAREZERWOWAL]->(rek) }
WITH c, rek, sum(podobienstwo) AS wynik_wspolpracy, count(DISTINCT inny) AS polecajacych
OPTIONAL MATCH (c)-[:WYPOZYCZYL]->(:Publikacja)-[:NALEZY_DO]->(k:Kategoria)<-[:NALEZY_DO]-(rek)
WITH rek, wynik_wspolpracy, polecajacych, count(k) AS zgodnosc_dziedzin
RETURN rek.publikacja_id AS publikacja_id, rek.tytul AS tytul, rek.typ AS typ,
       polecajacych, wynik_wspolpracy, zgodnosc_dziedzin,
       wynik_wspolpracy + 2 * zgodnosc_dziedzin AS wynik
ORDER BY wynik DESC, tytul
LIMIT $limit;

// name: popularne_w_dziedzinach
// opis: Q7. Rekomendacje „na start” – najpopularniejsze publikacje w dziedzinach, w których czytelnik wypożyczał/oceniał (OPTIONAL MATCH)
MATCH (c:Czytelnik {czytelnik_id: $czytelnik_id})
OPTIONAL MATCH (c)-[:WYPOZYCZYL|OCENIL]->(:Publikacja)-[:NALEZY_DO]->(k:Kategoria)
WITH c, k, count(*) AS waga
ORDER BY waga DESC
WITH c, collect(k)[0..3] AS ulubione
MATCH (rek:Publikacja)-[:NALEZY_DO]->(kr:Kategoria)
WHERE (size(ulubione) = 0 OR kr IN ulubione)
  AND NOT EXISTS { MATCH (c)-[:WYPOZYCZYL|ZAREZERWOWAL]->(rek) }
OPTIONAL MATCH (rek)<-[w:WYPOZYCZYL]-(:Czytelnik)
WITH rek, kr, count(w) AS wypozyczen
RETURN rek.publikacja_id AS publikacja_id, rek.tytul AS tytul, kr.nazwa AS dziedzina, wypozyczen
ORDER BY wypozyczen DESC, tytul
LIMIT $limit;

// name: najczesciej_cytowane_w_dziedzinach
// opis: Q8. Najczęściej cytowane publikacje w każdej dziedzinie (TOP 3) z liczbą cytowań i średnią oceną – agregacje, WITH, OPTIONAL MATCH
MATCH (k:Kategoria)<-[:NALEZY_DO]-(p:Publikacja)
OPTIONAL MATCH (p)<-[c:CYTUJE]-(:Publikacja)
WITH k, p, count(c) AS cytowan
OPTIONAL MATCH (p)<-[o:OCENIL]-(:Czytelnik)
WITH k, p, cytowan, avg(o.ocena) AS ocena
ORDER BY cytowan DESC, p.tytul
WITH k, sum(cytowan) AS cytowan_w_dziedzinie,
     collect({tytul: p.tytul, cytowan: cytowan, ocena: round(coalesce(ocena, 0.0), 2)})[0..3] AS top3
RETURN k.nazwa AS dziedzina, cytowan_w_dziedzinie, top3
ORDER BY cytowan_w_dziedzinie DESC;

// name: autorzy_wspolpraca
// opis: Q9. Autorzy z największą liczbą współautorów i wspólnych prac
MATCH (a:Autor)-[:NAPISAL]->(p:Publikacja)<-[:NAPISAL]-(b:Autor)
WHERE a <> b
WITH a, count(DISTINCT b) AS wspolautorow, count(DISTINCT p) AS prac_zespolowych
OPTIONAL MATCH (a)-[:NAPISAL]->(wszystkie:Publikacja)
WITH a, wspolautorow, prac_zespolowych, count(DISTINCT wszystkie) AS prac
RETURN a.autor_id AS autor_id, a.imie + ' ' + a.nazwisko AS autor, prac, prac_zespolowych, wspolautorow
ORDER BY wspolautorow DESC, prac DESC
LIMIT 10;

// name: stopien_wspolautorstwa
// opis: Q10. Najkrótsza ścieżka współautorstwa między dwoma autorami ("liczba Erdősa") – shortestPath, ścieżka zmiennej długości
MATCH (a:Autor {autor_id: $autor_a}), (b:Autor {autor_id: $autor_b})
MATCH p = shortestPath((a)-[:NAPISAL*..12]-(b))
RETURN length(p) / 2 AS stopien,
       [n IN nodes(p) | CASE WHEN n:Autor THEN n.imie + ' ' + n.nazwisko ELSE '«' + n.tytul + '»' END] AS sciezka;

// name: miasta_aktywnosc
// opis: Q11. Aktywność czytelników w miastach a sieć filii – gdzie warto otworzyć punkt (OPTIONAL MATCH, kilka agregacji)
MATCH (m:Miasto)
OPTIONAL MATCH (m)<-[:MIESZKA_W]-(c:Czytelnik)
WITH m, count(c) AS czytelnikow
OPTIONAL MATCH (m)<-[:W_MIESCIE]-(f:Filia)
WITH m, czytelnikow, count(f) AS filii
OPTIONAL MATCH (m)<-[:MIESZKA_W]-(:Czytelnik)-[w:WYPOZYCZYL]->(:Publikacja)
WITH m, czytelnikow, filii, count(w) AS wypozyczen
RETURN m.nazwa AS miasto, czytelnikow, filii, wypozyczen,
       CASE WHEN czytelnikow = 0 THEN 0.0 ELSE round(toFloat(wypozyczen) / czytelnikow, 1) END AS wypozyczen_na_czytelnika
ORDER BY filii, czytelnikow DESC;
