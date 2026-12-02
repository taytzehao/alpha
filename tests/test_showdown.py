from core.pokeleague.rules import load_rules, parse_rules
from core.pokeleague.showdown import to_showdown_team
from core.pokeleague.team import Team, TeamMember

GARCHOMP = TeamMember("garchomp", "rough-skin", ("earthquake", "outrage"))
GENGAR = TeamMember("gengar", "cursed-body", ("shadow-ball",))


def test_a_member_becomes_a_showdown_set_with_the_season_stats():
    [garchomp] = to_showdown_team(Team("T", (GARCHOMP,)), load_rules("season1"))

    assert garchomp == {
        "species": "garchomp",
        "ability": "rough-skin",
        "moves": ["earthquake", "outrage"],
        "level": 50,
        "nature": "serious",
        "ivs": {"hp": 31, "atk": 31, "def": 31, "spa": 31, "spd": 31, "spe": 31},
        "evs": {"hp": 0, "atk": 0, "def": 0, "spa": 0, "spd": 0, "spe": 0},
    }


def test_a_new_season_can_change_level_ivs_and_evs():
    rules = parse_rules({"season": "S2", "name": "Season 2", "level": 100, "iv": 0, "ev": 252})

    [garchomp] = to_showdown_team(Team("T", (GARCHOMP,)), rules)

    assert (garchomp["level"], garchomp["ivs"]["spe"], garchomp["evs"]["atk"]) == (100, 0, 252)


def test_slot_order_is_kept_so_slot_1_leads():
    team = to_showdown_team(Team("T", (GENGAR, GARCHOMP)), load_rules("season1"))

    assert [s["species"] for s in team] == ["gengar", "garchomp"]
