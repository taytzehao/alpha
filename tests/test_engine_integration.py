"""End-to-end check against a running engine.

Start one with ``docker compose up engine`` and run with ``ENGINE_URL=http://localhost:3000``.
"""

import os

import pytest

from core.pokeleague.engine import BattleEngine

pytestmark = pytest.mark.skipif("ENGINE_URL" not in os.environ, reason="needs a running engine: set ENGINE_URL")

STATS = {"hp": 0, "atk": 0, "def": 0, "spa": 0, "spd": 0, "spe": 0}


def league_set(species, ability, moves):
    return {
        "species": species,
        "ability": ability,
        "moves": moves,
        "level": 50,
        "nature": "serious",
        "ivs": {stat: 31 for stat in STATS},
        "evs": STATS,
    }


def test_engine_runs_a_battle_with_pokeapi_names():
    garchomp = league_set("garchomp", "rough-skin", ["earthquake", "outrage", "fire-fang", "stone-edge"])
    mr_mime = league_set("mr-mime", "filter", ["psychic"])
    magikarp = league_set("magikarp", "swift-swim", ["splash"])

    result = BattleEngine.from_env().battle([garchomp, mr_mime], [magikarp], seed=1)

    assert result.winner == "p1"
    assert any(line.startswith("|switch|p1a: Garchomp|Garchomp, L50") for line in result.log)
