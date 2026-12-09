# Plany wykonania – uzasadnienie indeksów

Każde zapytanie zmierzono bez indeksu i z indeksem (`EXPLAIN (ANALYZE, BUFFERS)`).

| Zapytanie | Koszt bez indeksu | Koszt z indeksem | Czas bez | Czas z |
|---|---|---|---|---|
| E1 – historia wypożyczeń czytelnika (profil) | 123.87 | 29.50 | 0.858 ms | 0.054 ms |
| E2 – zaległe zwroty (indeks częściowy) | 82.45 | 19.24 | 0.150 ms | 0.080 ms |
| E3 – płatności z ostatniego miesiąca (raport przychodu) | 60.85 | 13.25 | 0.892 ms | 0.095 ms |

Rozmiar danych: rezerwacje = 5656 wierszy, platnosci = 1188 wierszy.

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
Limit  (cost=123.84..123.87 rows=9 width=29) (actual time=0.833..0.837 rows=14 loops=1)
  Buffers: shared hit=53
  ->  Sort  (cost=123.84..123.87 rows=9 width=29) (actual time=0.831..0.833 rows=14 loops=1)
        Sort Key: data_od DESC
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=53
        ->  Seq Scan on rezerwacje  (cost=0.00..123.70 rows=9 width=29) (actual time=0.059..0.815 rows=14 loops=1)
              Filter: (czytelnik_id = 42)
              Rows Removed by Filter: 5642
              Buffers: shared hit=53
Planning Time: 0.105 ms
Execution Time: 0.858 ms
```

**Z indeksem:**

```
Limit  (cost=29.48..29.50 rows=9 width=29) (actual time=0.036..0.039 rows=14 loops=1)
  Buffers: shared hit=14
  ->  Sort  (cost=29.48..29.50 rows=9 width=29) (actual time=0.035..0.037 rows=14 loops=1)
        Sort Key: data_od DESC
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=14
        ->  Bitmap Heap Scan on rezerwacje  (cost=4.35..29.34 rows=9 width=29) (actual time=0.014..0.027 rows=14 loops=1)
              Recheck Cond: (czytelnik_id = 42)
              Heap Blocks: exact=12
              Buffers: shared hit=14
              ->  Bitmap Index Scan on ix_rezerwacje_czytelnik_data  (cost=0.00..4.35 rows=9 width=0) (actual time=0.008..0.009 rows=14 loops=1)
                    Index Cond: (czytelnik_id = 42)
                    Buffers: shared hit=2
Planning Time: 0.079 ms
Execution Time: 0.054 ms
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
Sort  (cost=81.93..82.45 rows=208 width=20) (actual time=0.118..0.120 rows=22 loops=1)
  Sort Key: data_do
  Sort Method: quicksort  Memory: 26kB
  Buffers: shared hit=13
  ->  Bitmap Heap Scan on rezerwacje  (cost=14.13..73.92 rows=208 width=20) (actual time=0.031..0.107 rows=22 loops=1)
        Recheck Cond: ((status)::text = ANY ('{zarezerwowana,wypozyczona}'::text[]))
        Filter: (((status)::text = 'wypozyczona'::text) AND (data_do < CURRENT_DATE))
        Rows Removed by Filter: 366
        Heap Blocks: exact=10
        Buffers: shared hit=13
        ->  Bitmap Index Scan on rezerwacje_bez_kolizji  (cost=0.00..14.08 rows=388 width=0) (actual time=0.020..0.021 rows=388 loops=1)
              Buffers: shared hit=3
Planning Time: 0.152 ms
Execution Time: 0.150 ms
```

**Z indeksem:**

```
Index Scan using ix_rezerwacje_wypozyczone_termin on rezerwacje  (cost=0.15..19.24 rows=208 width=20) (actual time=0.026..0.055 rows=22 loops=1)
  Index Cond: (data_do < CURRENT_DATE)
  Buffers: shared hit=11
Planning Time: 0.264 ms
Execution Time: 0.080 ms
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
GroupAggregate  (cost=59.88..60.85 rows=43 width=40) (actual time=0.850..0.874 rows=25 loops=1)
  Group Key: (date_trunc('day'::text, data_platnosci))
  Buffers: shared hit=20
  ->  Sort  (cost=59.88..59.99 rows=43 width=13) (actual time=0.845..0.848 rows=44 loops=1)
        Sort Key: (date_trunc('day'::text, data_platnosci))
        Sort Method: quicksort  Memory: 26kB
        Buffers: shared hit=20
        ->  Seq Scan on platnosci  (cost=0.00..58.72 rows=43 width=13) (actual time=0.621..0.831 rows=44 loops=1)
              Filter: ((data_platnosci < date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone)) AND (data_platnosci >= (date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone) - '1 mon'::interval)))
              Rows Removed by Filter: 1144
              Buffers: shared hit=20
Planning Time: 0.098 ms
Execution Time: 0.892 ms
```

**Z indeksem:**

```
GroupAggregate  (cost=12.29..13.25 rows=43 width=40) (actual time=0.048..0.073 rows=25 loops=1)
  Group Key: (date_trunc('day'::text, data_platnosci))
  Buffers: shared hit=18
  ->  Sort  (cost=12.29..12.39 rows=43 width=13) (actual time=0.043..0.045 rows=44 loops=1)
        Sort Key: (date_trunc('day'::text, data_platnosci))
        Sort Method: quicksort  Memory: 26kB
        Buffers: shared hit=18
        ->  Index Scan using ix_platnosci_data on platnosci  (cost=0.29..11.12 rows=43 width=13) (actual time=0.009..0.033 rows=44 loops=1)
              Index Cond: ((data_platnosci >= (date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone) - '1 mon'::interval)) AND (data_platnosci < date_trunc('month'::text, (CURRENT_DATE)::timestamp with time zone)))
              Buffers: shared hit=18
Planning:
  Buffers: shared hit=3
Planning Time: 0.133 ms
Execution Time: 0.095 ms
```
