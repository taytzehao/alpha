"""The builder's catalog, read from the committed snapshot, so these double as data checks."""

import pytest

from core.pokeleague.catalog import (
    MoveOption,
    PokemonOption,
    category_members,
    move_options,
    pokemon_options,
)
from core.pokeleague.rules import load_rules, parse_rules


def names(options) -> list[str]:
    return [o.name for o in options]


def rules(**fields):
    return parse_rules({"season": "S2", "name": "Season 2", **fields})


# --- Pokémon ---------------------------------------------------------------------


def test_with_no_rules_every_species_is_offered_a_to_z():
    options = pokemon_options()

    assert len(options) == 1025
    assert names(options) == sorted(names(options))


def test_an_option_has_types_bst_and_abilities_hidden_last():
    garchomp = {p.name: p for p in pokemon_options()}["garchomp"]

    assert garchomp == PokemonOption("garchomp", ("dragon", "ground"), 600, ("sand-veil", "rough-skin"))


def test_legendary_and_mythical_come_from_the_species_flags():
    assert len(category_members("legendary")) == 71
    assert len(category_members("mythical")) == 23
    assert "mewtwo" in category_members("legendary")
    assert "mew" in category_members("mythical")


def test_paradox_and_ultra_beasts_are_found_by_their_signature_abilities():
    paradox, ultra_beasts = category_members("paradox"), category_members("ultra-beast")

    assert len(paradox) == 20
    assert {"great-tusk", "iron-valiant", "walking-wake", "iron-crown"} <= paradox
    assert len(ultra_beasts) == 11
    assert {"nihilego", "poipole", "blacephalon"} <= ultra_beasts


def test_an_unknown_category_is_an_error():
    with pytest.raises(ValueError, match="shiny"):
        category_members("shiny")


def test_season_1_offers_everything_outside_its_banned_categories():
    offered = set(names(pokemon_options(load_rules("season1"))))

    assert len(offered) == 1025 - 71 - 23 - 20 - 11
    assert "garchomp" in offered
    assert not offered & {"mewtwo", "mew", "great-tusk", "nihilego"}


def test_banned_pokemon_are_not_offered():
    offered = names(pokemon_options(rules(banned_pokemon=["garchomp"])))

    assert "garchomp" not in offered
    assert "gengar" in offered


# --- Moves -------------------------------------------------------------------------


def test_a_pokemon_is_offered_its_learnset_a_to_z():
    moves = move_options("gengar")

    assert names(moves) == sorted(names(moves))
    by_name = {m.name: m for m in moves}
    assert by_name["shadow-ball"] == MoveOption("shadow-ball", "ghost", 80)
    assert by_name["hypnosis"].power is None


def test_banned_moves_are_not_offered():
    offered = names(move_options("gengar", rules(banned_moves=["shadow-ball"])))

    assert "shadow-ball" not in offered
    assert "sludge-bomb" in offered


def test_with_no_pokemon_every_learnable_move_is_offered():
    moves = move_options()

    assert len(moves) == 798
    assert names(moves) == sorted(names(moves))


def test_an_unknown_pokemon_has_no_moves():
    assert move_options("missingno") == []
