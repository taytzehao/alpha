"""Build the local SQLite Pokédex from PokeAPI.

    python -m data.fetch_pokeapi [--db data/pokeleague.sqlite] [--refresh]

Raw responses are cached under data/cache/pokeapi, so a rebuild only calls
PokeAPI for what it has never fetched (or everything, with --refresh). The
database is written to a temp file and swapped in at the end, so a failed run
never damages the existing snapshot.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from data.pokeapi_client import BASE_URL, PokeApiClient
from data.pokeapi_transform import (
    Rows,
    ability_rows,
    evolution_rows,
    move_rows,
    nature_rows,
    pokemon_rows,
    species_rows,
    type_rows,
)

DATA_DIR = Path(__file__).resolve().parent
DEFAULT_DB = DATA_DIR / "pokeleague.sqlite"
DEFAULT_CACHE = DATA_DIR / "cache" / "pokeapi"
SCHEMA = DATA_DIR / "schema.sql"
SCHEMA_VERSION = "1"

# Loaded in this order; foreign keys are checked once everything is in.
RESOURCES: list[tuple[str, Callable[[dict], Rows]]] = [
    ("type", type_rows),
    ("ability", ability_rows),
    ("move", move_rows),
    ("pokemon-species", species_rows),
    ("pokemon", pokemon_rows),
    ("evolution-chain", evolution_rows),
    ("nature", nature_rows),
]


def build_database(
    client: PokeApiClient,
    db_path: str | Path,
    *,
    workers: int = 8,
    log: Callable[[str], None] = print,
) -> None:
    db_path = Path(db_path)
    tmp_path = db_path.with_name(db_path.name + ".tmp")
    tmp_path.unlink(missing_ok=True)
    try:
        conn = sqlite3.connect(tmp_path)
        try:
            conn.executescript(SCHEMA.read_text())
            with conn:
                for resource, transform in RESOURCES:
                    _load(conn, client, resource, transform, workers, log)
                _write_meta(conn)
                _check_foreign_keys(conn)
            conn.execute("VACUUM")
        finally:
            conn.close()
        os.replace(tmp_path, db_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    log(f"wrote {db_path}")


def _load(conn, client, resource, transform, workers, log) -> None:
    urls = client.list_urls(resource)
    hits, misses = client.hits, client.misses
    for done, response in enumerate(client.fetch_all(urls, workers=workers), start=1):
        for table, rows in transform(response).items():
            _insert(conn, table, rows)
        if done % 250 == 0:
            log(f"{resource}: {done}/{len(urls)}")
    log(
        f"{resource}: {len(urls)} loaded "
        f"(cache hits {client.hits - hits}, fetched {client.misses - misses})"
    )


def _insert(conn: sqlite3.Connection, table: str, rows: list[dict]) -> None:
    if not rows:
        return
    columns = list(rows[0])
    conn.executemany(
        f"INSERT INTO {table} ({', '.join(columns)}) "
        f"VALUES ({', '.join(':' + c for c in columns)})",
        rows,
    )


def _write_meta(conn: sqlite3.Connection) -> None:
    tables = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'meta' ORDER BY name"
        )
    ]
    meta = {
        "source": BASE_URL,
        "schema_version": SCHEMA_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **{
            f"rows.{t}": str(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
            for t in tables
        },
    }
    conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", meta.items())


def _check_foreign_keys(conn: sqlite3.Connection) -> None:
    problems = conn.execute("PRAGMA foreign_key_check").fetchall()
    if problems:
        sample = ", ".join(f"{table} -> {parent}" for table, _, parent, _ in problems[:5])
        raise ValueError(f"{len(problems)} dangling references, e.g. {sample}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="output SQLite file")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE, help="raw response cache")
    parser.add_argument("--workers", type=int, default=8, help="concurrent PokeAPI requests")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache and refetch everything")
    args = parser.parse_args(argv)

    client = PokeApiClient(args.cache_dir, refresh=args.refresh)
    build_database(client, args.db, workers=args.workers)


if __name__ == "__main__":
    main()
