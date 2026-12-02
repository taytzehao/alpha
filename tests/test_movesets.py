"""Move sets for the recommender, built from the committed snapshot."""

from functools import cache

import pytest

from core.pokeleague.movesets import SKIP_MOVES, build_set
from core.pokeleague.rules import load_rules, parse_rules
from data.pokedex_store import load_learnsets, load_pokemon, load_type_chart

S1 = load_rules("season1")


@cache
def data():
    return {p.name: p for p in load_pokemon()}, load_learnsets(), load_type_chart()


def set_for(name, rules=S1, threats=None):
    pokemon, learnsets, chart = data()
    return build_set(pokemon[name], learnsets[name], rules, chart, threats)


def test_a_set_has_its_strongest_stab_moves_and_its_best_ability():
    garchomp = set_for("garchomp")

    assert garchomp.pokemon == "garchomp"
    assert garchomp.ability == "rough-skin"
    assert "earthquake" in garchomp.moves
    assert {"outrage", "dragon-claw", "dragon-rush", "scale-shot"} & set(garchomp.moves)
    assert len(garchomp.moves) <= 4


@pytest.mark.parametrize("name, ability", [("azumarill", "huge-power"), ("medicham", "pure-power")])
def test_attack_doubling_abilities_win_over_the_rest(name, ability):
    assert set_for(name).ability == ability


def test_moves_come_from_the_learnset_and_skip_risky_ones():
    pokemon, learnsets, _ = data()
    for name in ("snorlax", "electrode", "garchomp", "gengar", "dragonite", "venusaur"):
        moves = set(set_for(name).moves)
        assert moves <= {m.name for m in learnsets[name]}
        assert not moves & SKIP_MOVES, name


def test_the_rules_limit_moves_and_ban_some():
    rules = parse_rules({"season": "S2", "name": "Season 2", "max_moves": 2, "banned_moves": ["earthquake"]})

    garchomp = set_for("garchomp", rules)

    assert len(garchomp.moves) <= 2
    assert "earthquake" not in garchomp.moves


def test_coverage_follows_the_threats():
    gengar = set_for("gengar", threats=[(("normal",), 1.0)])

    assert gengar.moves
    assert not {"shadow-ball", "hex", "shadow-punch"} & set(gengar.moves)


def test_a_pokemon_with_no_damaging_moves_gets_none():
    assert set_for("wobbuffet").moves == ()
