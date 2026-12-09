// =====================================================================
// OPCJONALNE – wymaga biblioteki Graph Data Science (GDS).
// W docker-compose.yml odkomentuj NEO4J_PLUGINS, aby ją zainstalować.
// Uruchamiaj w Neo4j Browser polecenie po poleceniu.
// =====================================================================

// 1) PageRank na sieci cytowań – "najbardziej wpływowe" publikacje
CALL gds.graph.project('cytowania', 'Publikacja', 'CYTUJE');

CALL gds.pageRank.stream('cytowania', {maxIterations: 20, dampingFactor: 0.85})
YIELD nodeId, score
RETURN gds.util.asNode(nodeId).tytul AS tytul, round(score, 3) AS pagerank
ORDER BY pagerank DESC
LIMIT 10;

CALL gds.graph.drop('cytowania');

// 2) Wykrywanie społeczności (Louvain) w sieci współautorstwa
CALL gds.graph.project.cypher(
  'wspolautorstwo',
  'MATCH (a:Autor) RETURN id(a) AS id',
  'MATCH (a:Autor)-[:NAPISAL]->(:Publikacja)<-[:NAPISAL]-(b:Autor) WHERE id(a) < id(b)
   RETURN id(a) AS source, id(b) AS target, count(*) AS weight'
);

CALL gds.louvain.stream('wspolautorstwo', {relationshipWeightProperty: 'weight'})
YIELD nodeId, communityId
WITH communityId, collect(gds.util.asNode(nodeId).nazwisko) AS autorzy
WHERE size(autorzy) > 2
RETURN communityId, size(autorzy) AS liczba, autorzy[0..8] AS przyklady
ORDER BY liczba DESC
LIMIT 10;

CALL gds.graph.drop('wspolautorstwo');
