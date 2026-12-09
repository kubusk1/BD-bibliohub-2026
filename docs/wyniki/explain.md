# Plany wykonania – uzasadnienie indeksów

Każde zapytanie zmierzono bez indeksu i z indeksem (`EXPLAIN (ANALYZE, BUFFERS)`).

| Zapytanie | Koszt bez indeksu | Koszt z indeksem | Czas bez | Czas z |
|---|---|---|---|---|
| E1 – historia wypożyczeń czytelnika (profil) | 128.03 | 29.71 | 0.218 ms | 0.068 ms |
| E2 – zaległe zwroty (indeks częściowy) | 84.57 | 19.22 | 0.050 ms | 0.011 ms |
| E3 – płatności z ostatniego miesiąca (raport przychodu) | 56.75 | 13.56 | 0.528 ms | 0.052 ms |

Rozmiar danych: rezerwacje = 5829 wierszy, platnosci = 1282 wierszy.

## E1 – historia wypożyczeń czytelnika (profil)

Indeks: `CREATE INDEX ix_rezerwacje_czytelnik_data ON rezerwacje (czytelnik_id, data_od DESC)`

```sql
SELECT rezerwacja_id, egzemplarz_id, status, data_od, data_do
FROM rezerwacje
WHERE czytelnik_id = 42
ORDER BY data_od DESC
LIMIT 20
```

**Bez indeksu:**

```
Limit  (cost=128.01..128.03 rows=9 width=29) (actual time=0.212..0.213 rows=10 loops=1)
  Buffers: shared hit=55
  ->  Sort  (cost=128.01..128.03 rows=9 width=29) (actual time=0.212..0.212 rows=10 loops=1)
        Sort Key: data_od DESC
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=55
        ->  Seq Scan on rezerwacje  (cost=0.00..127.86 rows=9 width=29) (actual time=0.058..0.208 rows=10 loops=1)
              Filter: (czytelnik_id = 42)
              Rows Removed by Filter: 5819
              Buffers: shared hit=55
Planning Time: 0.030 ms
Execution Time: 0.218 ms
```

**Z indeksem:**

```
Limit  (cost=29.69..29.71 rows=9 width=29) (actual time=0.044..0.046 rows=10 loops=1)
  Buffers: shared hit=11
  ->  Sort  (cost=29.69..29.71 rows=9 width=29) (actual time=0.044..0.045 rows=10 loops=1)
        Sort Key: data_od DESC
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=11
        ->  Bitmap Heap Scan on rezerwacje  (cost=4.35..29.54 rows=9 width=29) (actual time=0.008..0.040 rows=10 loops=1)
              Recheck Cond: (czytelnik_id = 42)
              Heap Blocks: exact=9
              Buffers: shared hit=11
              ->  Bitmap Index Scan on ix_rezerwacje_czytelnik_data  (cost=0.00..4.35 rows=9 width=0) (actual time=0.005..0.005 rows=10 loops=1)
                    Index Cond: (czytelnik_id = 42)
                    Buffers: shared hit=2
Planning Time: 0.035 ms
Execution Time: 0.068 ms
```

## E2 – zaległe zwroty (indeks częściowy)

Indeks: `CREATE INDEX ix_rezerwacje_wypozyczone_termin ON rezerwacje (data_do) WHERE status = 'wypozyczona'`

```sql
SELECT rezerwacja_id, czytelnik_id, egzemplarz_id, data_do
FROM rezerwacje
WHERE status = 'wypozyczona' AND data_do < CURRENT_DATE
ORDER BY data_do
```

**Bez indeksu:**

```
Sort  (cost=84.04..84.57 rows=209 width=20) (actual time=0.041..0.041 rows=8 loops=1)
  Sort Key: data_do
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=13
  ->  Bitmap Heap Scan on rezerwacje  (cost=14.15..75.99 rows=209 width=20) (actual time=0.010..0.038 rows=8 loops=1)
        Recheck Cond: ((status)::text = ANY ('{zarezerwowana,wypozyczona}'::text[]))
        Filter: (((status)::text = 'wypozyczona'::text) AND (data_do < CURRENT_DATE))
        Rows Removed by Filter: 383
        Heap Blocks: exact=10
        Buffers: shared hit=13
        ->  Bitmap Index Scan on rezerwacje_bez_kolizji  (cost=0.00..14.10 rows=391 width=0) (actual time=0.007..0.007 rows=392 loops=1)
              Buffers: shared hit=3
Planning Time: 0.036 ms
Execution Time: 0.050 ms
```

**Z indeksem:**

```
Index Scan using ix_rezerwacje_wypozyczone_termin on rezerwacje  (cost=0.15..19.22 rows=209 width=20) (actual time=0.004..0.006 rows=8 loops=1)
  Index Cond: (data_do < CURRENT_DATE)
  Buffers: shared hit=8
Planning Time: 0.043 ms
Execution Time: 0.011 ms
```

## E3 – płatności z ostatniego miesiąca (raport przychodu)

Indeks: `CREATE INDEX ix_platnosci_data ON platnosci (data_platnosci)`

```sql
SELECT date_trunc('day', data_platnosci) AS dzien, sum(kwota)
FROM platnosci
WHERE data_platnosci >= date_trunc('month', CURRENT_DATE) - interval '1 month'
  AND data_platnosci <  date_trunc('month', CURRENT_DATE)
GROUP BY 1 ORDER BY 1
```

**Bez indeksu:**

```
GroupAggregate  (cost=55.47..56.75 rows=57 width=40) (actual time=0.501..0.518 rows=25 loops=1)
  Group Key: (date_trunc('day'::text, data_platnosci))
  Buffers: shared hit=12
  ->  Sort  (cost=55.47..55.61 rows=57 width=13) (actual time=0.497..0.500 rows=61 loops=1)
        Sort Key: (date_trunc('day'::text, data_platnosci))
        Sort Method: quicksort  Memory: 27kB
        Buffers: shared hit=12
        ->  Seq Scan on platnosci  (cost=0.00..53.81 rows=57 width=13) (actual time=0.406..0.488 rows=61 loops=1)
              Filter: ((data_platnosci < date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone)) AND (data_platnosci >= (date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone) - '1 mon'::interval)))
              Rows Removed by Filter: 1221
              Buffers: shared hit=12
Planning Time: 0.044 ms
Execution Time: 0.528 ms
```

**Z indeksem:**

```
GroupAggregate  (cost=12.27..13.56 rows=57 width=40) (actual time=0.029..0.042 rows=25 loops=1)
  Group Key: (date_trunc('day'::text, data_platnosci))
  Buffers: shared hit=12
  ->  Sort  (cost=12.27..12.42 rows=57 width=13) (actual time=0.026..0.028 rows=61 loops=1)
        Sort Key: (date_trunc('day'::text, data_platnosci))
        Sort Method: quicksort  Memory: 27kB
        Buffers: shared hit=12
        ->  Index Scan using ix_platnosci_data on platnosci  (cost=0.29..10.61 rows=57 width=13) (actual time=0.006..0.021 rows=61 loops=1)
              Index Cond: ((data_platnosci >= (date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone) - '1 mon'::interval)) AND (data_platnosci < date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone)))
              Buffers: shared hit=12
Planning Time: 0.043 ms
Execution Time: 0.052 ms
```
