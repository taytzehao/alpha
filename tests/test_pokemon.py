from core.pokedex.pokemon import display_name, stats_at_level
from tests.factories import GENGAR, SHEDINJA


def test_base_stats_read_by_short_key_and_total():
    assert GENGAR.stats["spa"] == 130
    assert GENGAR.stats["spe"] == 110
    assert GENGAR.stats["bst"] == 500


def test_level_50_stats_with_ivs_31_evs_0_neutral_nature():
    assert stats_at_level(GENGAR, level=50, iv=31, ev=0) == {
        "hp": 135, "atk": 85, "def": 80, "spa": 150, "spd": 95, "spe": 130,
    }


def test_evs_add_a_quarter_point_each():
    assert stats_at_level(GENGAR, level=50, iv=31, ev=252)["spe"] == 162


def test_shedinja_always_has_1_hp():
    assert stats_at_level(SHEDINJA, level=50, iv=31, ev=0)["hp"] == 1


def test_display_name_title_cases_slugs():
    assert display_name("gengar") == "Gengar"
    assert display_name("tapu-koko") == "Tapu Koko"


def test_display_name_keeps_official_punctuation():
    assert display_name("mr-mime") == "Mr. Mime"
    assert display_name("ho-oh") == "Ho-Oh"
    assert display_name("type-null") == "Type: Null"
