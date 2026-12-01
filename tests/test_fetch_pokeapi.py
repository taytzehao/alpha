import json
import sqlite3
import urllib.request
from pathlib import Path

import pytest

from data.fetch_pokeapi import build_database, main
from data.pokeapi_client import BASE_URL, PokeApiClient

FIXTURES = Path(__file__).parent / "fixtures" / "pokeapi"
# Eevee's chain points at species outside the fixture world; one test uses it on purpose.
OUTSIDE_WORLD = {"evolution-chain_67"}


def fixture_fetch(exclude=OUTSIDE_WORLD):
    """Serve trimmed fixtures as if they were PokeAPI, including list endpoints."""
    files = {f.stem: f for f in FIXTURES.glob("*.json") if f.stem not in exclude}

    def fetch(url):
        path, _, query = url.removeprefix(BASE_URL).partition("?")
        path = path.strip("/")
        if query:
            ids = sorted(int(stem.rsplit("_", 1)[1]) for stem in files if stem.rsplit("_", 1)[0] == path)
            return {"count": len(ids), "results": [{"url": f"{BASE_URL}{path}/{i}/"} for i in ids]}
        resource, ident = path.split("/")
        return json.loads(files[f"{resource}_{ident}"].read_text())

    return fetch


def build(tmp_path, fetch=None):
    client = PokeApiClient(tmp_path / "cache", fetch=fetch or fixture_fetch())
    db = tmp_path / "pokeleague.sqlite"
    build_database(client, db, log=lambda msg: None)
    return client, db


def query(db, sql, *params):
    with sqlite3.connect(db) as conn:
        return conn.execute(sql, params).fetchall()


def test_builds_a_queryable_pokedex(tmp_path):
    _, db = build(tmp_path)

    assert query(db, "SELECT bst FROM pokemon WHERE name = 'garchomp'") == [(600,)]
    assert query(
        db,
        """SELECT t.name FROM pokemon_type pt JOIN type t ON t.id = pt.type_id
           WHERE pt.pokemon_id = 445 ORDER BY pt.slot""",
    ) == [("dragon",), ("ground",)]
    assert query(
        db,
        """SELECT a.name FROM pokemon_ability pa JOIN ability a ON a.id = pa.ability_id
           WHERE pa.pokemon_id = 445 AND pa.is_hidden""",
    ) == [("rough-skin",)]
    assert ("earthquake",) in query(
        db,
        """SELECT DISTINCT m.name FROM pokemon_move pm JOIN move m ON m.id = pm.move_id
           WHERE pm.pokemon_id = 445""",
    )
    assert query(
        db,
        """SELECT p.name FROM species s JOIN pokemon p ON p.species_id = s.id
           WHERE NOT s.is_legendary AND NOT s.is_mythical""",
    ) == [("garchomp",)]
    assert query(db, "SELECT COUNT(*) FROM evolution WHERE chain_id = 230") == [(2,)]
    assert query(db, "SELECT COUNT(*) FROM type") == [(21,)]


def test_records_build_metadata(tmp_path):
    _, db = build(tmp_path)
    meta = dict(query(db, "SELECT key, value FROM meta"))

    assert meta["source"] == BASE_URL
    assert meta["schema_version"] == "1"
    assert meta["built_at"]
    assert meta["rows.pokemon"] == "1"
    assert meta["rows.move"] == "7"


def test_rejects_dangling_references(tmp_path):
    with pytest.raises(ValueError, match="dangling"):
        build(tmp_path, fetch=fixture_fetch(exclude=set()))

    assert not (tmp_path / "pokeleague.sqlite").exists()


def test_failed_build_keeps_the_previous_database(tmp_path):
    db = tmp_path / "pokeleague.sqlite"
    db.write_bytes(b"previous snapshot")
    serve = fixture_fetch()

    def breaks_on_pokemon(url):
        if url.startswith(f"{BASE_URL}pokemon/445"):
            raise RuntimeError("PokeAPI went away")
        return serve(url)

    with pytest.raises(RuntimeError):
        build(tmp_path, fetch=breaks_on_pokemon)

    assert db.read_bytes() == b"previous snapshot"
    assert [p.name for p in tmp_path.iterdir() if p.suffix == ".tmp"] == []


def test_successful_build_leaves_no_temp_file(tmp_path):
    build(tmp_path)

    assert sorted(p.name for p in tmp_path.iterdir()) == ["cache", "pokeleague.sqlite"]


def test_rebuild_is_served_entirely_from_cache(tmp_path):
    build(tmp_path)

    def offline(url):
        raise AssertionError(f"should not fetch {url}")

    client, db = build(tmp_path, fetch=offline)

    assert client.misses == 0
    assert query(db, "SELECT name FROM pokemon") == [("garchomp",)]


def test_cli_builds_from_a_warm_cache(tmp_path, monkeypatch):
    build(tmp_path)

    def no_network(*args, **kwargs):
        raise AssertionError("CLI should have used the cache")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    db = tmp_path / "cli.sqlite"

    main(["--db", str(db), "--cache-dir", str(tmp_path / "cache"), "--workers", "2"])

    assert query(db, "SELECT name FROM pokemon") == [("garchomp",)]
