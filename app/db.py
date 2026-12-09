"""Połączenia z trzema bazami danych."""
from functools import lru_cache

import psycopg
from psycopg.rows import dict_row
from pymongo import MongoClient
from neo4j import GraphDatabase

from app import config


# ---------------------------------------------------------------- PostgreSQL
def pg_connect(autocommit: bool = False) -> psycopg.Connection:
    """Nowe połączenie z PostgreSQL; wiersze jako słowniki."""
    return psycopg.connect(config.POSTGRES_DSN, row_factory=dict_row, autocommit=autocommit,
                           connect_timeout=config.TIMEOUT_POLACZENIA_S)


def pg_query(sql: str, params=None) -> list[dict]:
    """Zapytanie tylko do odczytu – zwraca listę słowników."""
    with pg_connect() as conn:
        return conn.execute(sql, params).fetchall()


# ------------------------------------------------------------------- MongoDB
@lru_cache
def mongo_client() -> MongoClient:
    ms = config.TIMEOUT_POLACZENIA_S * 1000
    return MongoClient(config.MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=ms, connectTimeoutMS=ms)


def mongo_db():
    return mongo_client()[config.MONGO_DB]


# --------------------------------------------------------------------- Neo4j
@lru_cache
def neo4j_driver():
    return GraphDatabase.driver(config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD),
                                connection_timeout=config.TIMEOUT_POLACZENIA_S,
                                max_transaction_retry_time=config.TIMEOUT_POLACZENIA_S)


def neo4j_query(cypher: str, **params) -> list[dict]:
    """Wykonuje zapytanie Cypher i zwraca wiersze jako słowniki."""
    records, _, _ = neo4j_driver().execute_query(cypher, params, database_=config.NEO4J_DATABASE)
    return [r.data() for r in records]


def zamknij_wszystko() -> None:
    if mongo_client.cache_info().currsize:
        mongo_client().close()
    if neo4j_driver.cache_info().currsize:
        neo4j_driver().close()
