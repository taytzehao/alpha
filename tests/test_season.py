import pytest

from core.pokeleague.season import Season, load_season
from tests.factories import GENGAR, MEWTWO, mon

RULES = {
    "id": "S9",
    "name": "Season 9",
    "battle": {"level": 50, "iv": 31, "ev": 0},
    "bans": [
        {"label": "legendary", "species_flag": "legendary"},
        {"label": "paradox", "pokemon": ["iron-valiant"]},
    ],
    "tier_caps": [{"over": 450, "max": 4}, {"over": 550, "max": 1}],
}


def test_ban_reason_comes_from_species_flags_and_named_lists():
    season = Season.from_dict(RULES)
    iron_valiant = mon("iron-valiant", "fairy fighting", 74, 130, 90, 120, 60, 116)

    assert season.ban_reason(MEWTWO) == "legendary"
    assert season.ban_reason(iron_valiant) == "paradox"
    assert season.ban_reason(GENGAR) is None
    assert season.is_legal(GENGAR) and not season.is_legal(MEWTWO)


def test_caps_a_bst_counts_toward_are_listed_highest_first():
    season = Season.from_dict(RULES)

    assert [c.over for c in season.caps_for(600)] == [550, 450]
    assert [c.over for c in season.caps_for(GENGAR.stats.bst)] == [450]
    assert season.caps_for(450) == []


def test_unknown_species_flag_is_rejected_when_loading():
    bad = {**RULES, "bans": [{"label": "shiny", "species_flag": "shiny"}]}

    with pytest.raises(ValueError, match="shiny"):
        Season.from_dict(bad)


def test_season_1_config_file_matches_the_brief():
    s1 = load_season("season1")

    assert (s1.id, s1.level, s1.iv, s1.ev, s1.team_size) == ("S1", 50, 31, 0, 6)
    assert [(c.over, c.max) for c in s1.tier_caps] == [(550, 1), (500, 2), (450, 4)]
    assert {b.label for b in s1.bans} == {"legendary", "mythical", "paradox", "Ultra Beast"}
    assert s1.ban_reason(mon("kartana", "grass steel", 59, 181, 131, 59, 31, 109)) == "Ultra Beast"


def test_bst_tiers_split_at_each_cap():
    assert load_season("season1").bst_tiers() == [
        ("≤ 450", None, 450), ("451–500", 451, 500), ("501–550", 501, 550), ("> 550", 551, None),
    ]
