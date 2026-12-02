import json
from dataclasses import asdict

import pytest

from core.pokeleague.rules import (
    BAN_CATEGORIES,
    LeagueRules,
    RulesError,
    TierCap,
    load_rules,
    parse_rules,
    parse_rules_json,
)

SEASON_1 = {
    "season": "S1",
    "name": "Season 1",
    "team_size": 6,
    "max_moves": 4,
    "banned_categories": ["legendary", "mythical", "paradox", "ultra-beast"],
    "banned_pokemon": [],
    "banned_moves": [],
    "tier_caps": [{"bst_over": 550, "max": 1}, {"bst_over": 500, "max": 2}, {"bst_over": 450, "max": 4}],
}


def errors_for(data) -> list[str]:
    with pytest.raises(RulesError) as raised:
        parse_rules(data)
    return raised.value.errors


def test_only_season_and_name_are_required():
    rules = parse_rules({"season": "S9", "name": "Open"})

    assert rules == LeagueRules(season="S9", name="Open")
    assert (rules.team_size, rules.max_moves) == (6, 4)
    assert (rules.level, rules.iv, rules.ev) == (50, 31, 0)
    assert rules.banned_categories == rules.banned_pokemon == rules.banned_moves == rules.tier_caps == ()


def test_season_1_shape_is_read_as_given():
    rules = parse_rules(SEASON_1)

    assert rules.banned_categories == BAN_CATEGORIES
    assert rules.tier_caps == (TierCap(550, 1), TierCap(500, 2), TierCap(450, 4))


def test_battle_format_can_change_between_seasons():
    rules = parse_rules({"season": "S2", "name": "Season 2", "level": 100, "iv": 0, "ev": 252})

    assert (rules.level, rules.iv, rules.ev) == (100, 0, 252)


def test_names_are_trimmed_and_lower_cased():
    rules = parse_rules({
        "season": " S2 ", "name": " Season 2 ",
        "banned_pokemon": [" Garchomp "], "banned_moves": ["U-Turn"], "banned_categories": [" Legendary"],
    })

    assert (rules.season, rules.name) == ("S2", "Season 2")
    assert rules.banned_pokemon == ("garchomp",)
    assert rules.banned_moves == ("u-turn",)
    assert rules.banned_categories == ("legendary",)


def test_every_problem_is_reported_at_once():
    errors = errors_for({
        "season": "",
        "team_size": 7,
        "max_moves": "four",
        "level": 101,
        "banned_categories": ["shiny"],
        "tier_caps": [{"bst_over": 500}],
        "colour": "red",
    })

    assert errors == [
        "Unknown field 'colour'.",
        "Season ID is required.",
        "Name is required.",
        "Team size must be a whole number from 1 to 6.",
        "Moves per Pokémon must be a whole number from 1 to 4.",
        "Level must be a whole number from 1 to 100.",
        "Unknown ban category 'shiny'. Use legendary, mythical, paradox or ultra-beast.",
        "Tier cap 1 needs a whole-number bst_over and max.",
    ]


@pytest.mark.parametrize("field, value, message", [
    ("iv", 32, "IVs must be a whole number from 0 to 31."),
    ("ev", -1, "EVs must be a whole number from 0 to 252."),
    ("team_size", True, "Team size must be a whole number from 1 to 6."),
    ("banned_pokemon", "garchomp", "Banned Pokémon must be a list of names."),
    ("banned_moves", [3], "Banned moves must be a list of names."),
    ("tier_caps", {"bst_over": 500, "max": 2}, "Tier caps must be a list."),
])
def test_wrong_types_and_ranges_are_rejected(field, value, message):
    assert errors_for({"season": "S2", "name": "Season 2", field: value}) == [message]


def test_tier_caps_must_be_sensible():
    errors = errors_for({
        "season": "S2", "name": "Season 2",
        "tier_caps": [
            {"bst_over": -5, "max": 1},
            {"bst_over": 500, "max": -1},
            "big",
            {"bst_over": 450, "max": 4, "min": 1},
        ],
    })

    assert errors == [
        "Tier cap 1: BST must be 0 or more.",
        "Tier cap 2: the most allowed must be 0 or more.",
        "Tier cap 3 needs a whole-number bst_over and max.",
        "Tier cap 4: unknown field 'min'.",
    ]


def test_a_ruleset_survives_a_round_trip_through_json():
    rules = parse_rules(SEASON_1)

    assert parse_rules_json(json.dumps(asdict(rules))) == rules
    assert parse_rules_json(json.dumps(asdict(rules)).encode()) == rules


def test_json_that_is_not_a_ruleset_is_explained():
    with pytest.raises(RulesError, match="not valid JSON"):
        parse_rules_json("{season: S1")
    with pytest.raises(RulesError, match="must be a JSON object"):
        parse_rules_json("[1, 2]")


def test_season_1_file_matches_the_brief():
    rules = load_rules("season1")

    assert rules == parse_rules(SEASON_1)


def test_the_season_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("POKELEAGUE_SEASON", "season1")

    assert load_rules().season == "S1"


def test_a_missing_season_file_is_a_rules_error():
    with pytest.raises(RulesError, match="No rules file"):
        load_rules("season99")
