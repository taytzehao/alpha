"""Team legality and export, checked against the committed snapshot."""

from dataclasses import replace

import pytest

from core.pokeleague.rules import TierCap, load_rules, parse_rules
from core.pokeleague.team import (
    Team,
    TeamError,
    TeamMember,
    TierUsage,
    export_filename,
    export_team,
    tier_usage,
    validate_team,
)

S1 = load_rules("season1")

GARCHOMP = TeamMember("garchomp", "rough-skin", ("earthquake", "outrage", "fire-fang", "stone-edge"))  # BST 600
LUCARIO = TeamMember("lucario", "justified", ("close-combat", "extreme-speed", "meteor-mash", "swords-dance"))  # 525
SCIZOR = TeamMember("scizor", "technician", ("bullet-punch", "u-turn", "swords-dance", "knock-off"))  # 500
GENGAR = TeamMember("gengar", "cursed-body", ("shadow-ball", "sludge-bomb", "focus-blast", "thunderbolt"))  # 500
AZUMARILL = TeamMember("azumarill", "huge-power", ("aqua-jet", "play-rough", "waterfall", "knock-off"))  # 420
MEDICHAM = TeamMember("medicham", "pure-power", ("high-jump-kick", "zen-headbutt", "bullet-punch", "ice-punch"))  # 410
DRAGONITE = TeamMember("dragonite", "multiscale", ("dragon-dance", "extreme-speed", "earthquake", "fire-punch"))  # 600

LEGAL = Team("Balanced", (GARCHOMP, LUCARIO, SCIZOR, GENGAR, AZUMARILL, MEDICHAM))


def team(*members: TeamMember) -> Team:
    return Team("Test", members)


def with_member(slot: int, member: TeamMember) -> Team:
    members = list(LEGAL.members)
    members[slot] = member
    return team(*members)


def season_2(**fields):
    return parse_rules({"season": "S2", "name": "Season 2", **fields})


# --- Legality -----------------------------------------------------------------------


def test_a_legal_team_has_nothing_to_fix():
    assert validate_team(LEGAL, S1) == []


def test_a_partly_built_team_says_how_many_are_left():
    assert validate_team(team(GARCHOMP, SCIZOR, GENGAR, AZUMARILL), S1) == ["Add 2 more Pokémon: a team has 6."]


def test_a_team_can_be_too_big_for_a_smaller_league():
    assert validate_team(LEGAL, season_2(team_size=3)) == ["Remove 3 Pokémon: a team has 3."]


def test_each_pokemon_may_appear_once():
    assert validate_team(with_member(2, GENGAR), S1) == ["Gengar is on the team twice."]


def test_an_unknown_pokemon_is_named():
    unknown = TeamMember("missingno", "", ("tackle",))

    assert validate_team(with_member(5, unknown), S1) == ["Unknown Pokémon 'missingno'."]


def test_banned_categories_and_pokemon_say_why():
    mewtwo = TeamMember("mewtwo", "pressure", ("psychic",))
    great_tusk = TeamMember("great-tusk", "protosynthesis", ("earthquake",))
    rules = season_2(team_size=3, banned_categories=["legendary", "paradox"], banned_pokemon=["garchomp"])

    assert validate_team(team(GARCHOMP, mewtwo, great_tusk), rules) == [
        "Garchomp is banned in Season 2.",
        "Mewtwo is banned (legendary).",
        "Great Tusk is banned (paradox).",
    ]


def test_the_ability_must_be_chosen_and_its_own():
    assert validate_team(with_member(0, replace(GARCHOMP, ability="")), S1) == ["Choose an ability for Garchomp."]
    assert validate_team(with_member(0, replace(GARCHOMP, ability="levitate")), S1) == [
        "Garchomp can't have Levitate."
    ]


def test_moves_must_be_learnable_allowed_and_within_the_limit():
    no_moves = replace(GARCHOMP, moves=())
    five_moves = replace(GARCHOMP, moves=(*GARCHOMP.moves, "dragon-claw"))
    unlearnable = replace(GARCHOMP, moves=("earthquake", "shadow-ball"))
    repeated = replace(GARCHOMP, moves=("earthquake", "earthquake"))

    assert validate_team(with_member(0, no_moves), S1) == ["Choose at least one move for Garchomp."]
    assert validate_team(with_member(0, five_moves), S1) == ["Garchomp has 5 moves; the most is 4."]
    assert validate_team(with_member(0, unlearnable), S1) == ["Garchomp can't learn Shadow Ball."]
    assert validate_team(with_member(0, repeated), S1) == ["Garchomp knows Earthquake twice."]
    assert validate_team(LEGAL, season_2(banned_moves=["earthquake"])) == ["Earthquake is banned in Season 2."]


def test_every_tier_cap_counts_every_member_above_it():
    problems = validate_team(with_member(5, DRAGONITE), S1)

    assert problems == [
        "At most 1 Pokémon over BST 550: this team has 2 (Garchomp, Dragonite).",
        "At most 2 Pokémon over BST 500: this team has 3 (Garchomp, Lucario, Dragonite).",
        "At most 4 Pokémon over BST 450: this team has 5 (Garchomp, Lucario, Scizor, Gengar, Dragonite).",
    ]


def test_every_problem_is_listed_at_once():
    problems = validate_team(team(replace(GARCHOMP, ability="levitate"), GENGAR, GENGAR), S1)

    assert problems == [
        "Add 3 more Pokémon: a team has 6.",
        "Gengar is on the team twice.",
        "Garchomp can't have Levitate.",
    ]


# --- Tier usage -------------------------------------------------------------------------


def test_tier_usage_counts_members_strictly_over_each_line():
    assert tier_usage(LEGAL, S1) == [
        TierUsage(TierCap(550, 1), 1),
        TierUsage(TierCap(500, 2), 2),
        TierUsage(TierCap(450, 4), 4),
    ]


def test_tier_usage_skips_unknown_pokemon():
    assert tier_usage(team(TeamMember("missingno", "", ())), S1)[0].used == 0


# --- Export -------------------------------------------------------------------------------


def test_export_is_the_submission_format_with_slot_1_leading():
    exported = export_team(LEGAL, S1)

    assert exported["season"] == "S1"
    assert exported["team"][0] == {
        "slot": 1,
        "pokemon": "garchomp",
        "ability": "rough-skin",
        "moves": ["earthquake", "outrage", "fire-fang", "stone-edge"],
    }
    assert [m["slot"] for m in exported["team"]] == [1, 2, 3, 4, 5, 6]


def test_an_illegal_team_is_not_exported():
    with pytest.raises(TeamError) as raised:
        export_team(with_member(2, GENGAR), S1)

    assert raised.value.errors == ["Gengar is on the team twice."]


@pytest.mark.parametrize("season, filename", [
    ("S1", "season1-team.json"),
    ("S12", "season12-team.json"),
    ("Winter Cup", "winter-cup-team.json"),
])
def test_export_filename_follows_the_season(season, filename):
    assert export_filename(season_2(season=season)) == filename
