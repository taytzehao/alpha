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


def test_engine_runs_a_batch_with_the_strongest_move_ai():
    garchomp = league_set("garchomp", "rough-skin", ["earthquake", "outrage", "fire-fang", "stone-edge"])
    magikarp = league_set("magikarp", "swift-swim", ["splash"])

    results = BattleEngine.from_env().battles([garchomp], [[magikarp], [magikarp]], seeds=[1, 2], ai="strongest")

    assert [(r.opponent, r.seed) for r in results] == [(0, 1), (0, 2), (1, 1), (1, 2)]
    assert all(r.won and r.foe_hp == 0 for r in results)


def test_species_whose_default_form_has_another_name_battle_under_their_species_name():
    from core.pokeleague.rules import load_rules
    from core.pokeleague.showdown import to_showdown_team
    from core.pokeleague.team import Team, TeamMember
    from data.pokedex_store import load_pokemon

    renamed = [p for p in load_pokemon() if p.form != p.name]
    members = [TeamMember(p.name, p.abilities[0].name, ("tackle",)) for p in renamed]
    magikarp = [league_set("magikarp", "swift-swim", ["splash"])]
    engine = BattleEngine.from_env()

    assert len(renamed) > 9
    for start in range(0, len(members), 6):
        team = to_showdown_team(Team("Renamed", tuple(members[start : start + 6])), load_rules("season1"))
        assert engine.battle(team, magikarp, seed=1).winner in ("p1", "p2", None)
