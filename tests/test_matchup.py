"""The 1-v-1 matchup model, checked on matchups whose outcome is well known."""

import numpy as np
import pytest

from core.pokeleague.matchup import MatchupModel
from core.pokeleague.rules import load_rules
from core.pokeleague.team import TeamMember

GARCHOMP = TeamMember("garchomp", "rough-skin", ("earthquake", "outrage", "stone-edge", "fire-fang"))
VOLCARONA = TeamMember("volcarona", "flame-body", ("bug-buzz", "fire-blast", "giga-drain", "hurricane"))
DRAGAPULT = TeamMember("dragapult", "clear-body", ("dragon-darts", "shadow-ball", "fire-blast", "u-turn"))
ROTOM = TeamMember("rotom", "levitate", ("thunderbolt", "shadow-ball"))
EARTHQUAKE_ONLY = TeamMember("garchomp", "rough-skin", ("earthquake",))


@pytest.fixture(scope="module")
def model():
    return MatchupModel.from_snapshot(load_rules("season1"))


def chance(model, ours, theirs) -> float:
    return float(model.win_chance([ours], [theirs])[0, 0])


def test_the_table_has_a_row_per_set_and_a_column_per_threat(model):
    table = model.win_chance([GARCHOMP, VOLCARONA], [DRAGAPULT, ROTOM, VOLCARONA])

    assert table.shape == (2, 3)
    assert ((table >= 0) & (table <= 1)).all()


def test_a_type_advantage_with_more_speed_is_a_near_certain_win(model):
    assert chance(model, GARCHOMP, VOLCARONA) > 0.9


def test_a_faster_foe_that_hits_back_hard_makes_a_coin_flip(model):
    assert 0.25 < chance(model, GARCHOMP, DRAGAPULT) < 0.75


def test_each_matchup_is_seen_the_same_way_from_both_sides(model):
    sets = [GARCHOMP, VOLCARONA, DRAGAPULT, ROTOM]
    table = model.win_chance(sets, sets)

    assert np.allclose(table + table.T, 1.0)


def test_abilities_that_give_immunity_count(model):
    assert chance(model, EARTHQUAKE_ONLY, ROTOM) < 0.2


def test_huge_power_makes_the_same_pokemon_stronger(model):
    moves = ("liquidation", "play-rough")
    huge = TeamMember("azumarill", "huge-power", moves)
    plain = TeamMember("azumarill", "thick-fat", moves)

    assert chance(model, huge, plain) > 0.6


def test_truant_halves_how_often_a_pokemon_attacks(model):
    moves = ("double-edge", "earthquake")
    truant = TeamMember("slaking", "truant", moves)
    unhindered = TeamMember("slaking", "pressure", moves)

    assert chance(model, truant, unhindered) < 0.4
