"""The committed PokeAPI snapshot must match the schema the code expects."""

import sqlite3

from data.fetch_pokeapi import DEFAULT_DB, SCHEMA, SCHEMA_VERSION


def columns_by_table(conn):
    tables = [
        name
        for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    ]
    return {t: [row[1] for row in conn.execute(f"PRAGMA table_info({t})")] for t in tables}


def test_snapshot_matches_schema_sql():
    expected = sqlite3.connect(":memory:")
    expected.executescript(SCHEMA.read_text())

    with sqlite3.connect(f"file:{DEFAULT_DB}?mode=ro", uri=True) as snapshot:
        assert columns_by_table(snapshot) == columns_by_table(expected)
        meta = dict(snapshot.execute("SELECT key, value FROM meta"))

    assert meta["schema_version"] == SCHEMA_VERSION
