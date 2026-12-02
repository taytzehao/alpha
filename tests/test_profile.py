from core.pokedex.profile import describe, legality, weak_to
from tests import factories as f
from tests.factories import BLISSEY, GARCHOMP, GENGAR, HAUNTER, MEWTWO

S = f.settings()


def test_summary_and_word_ratings_come_from_stat_thresholds():
    gengar = describe(GENGAR, S)

    assert gengar.summary == "Fast and hits very hard with special moves. Easy to knock out."
    assert [(g.label, g.word, g.value) for g in gengar.glance] == [
        ("Speed", "Fast", 110),
        ("Power", "Hits very hard (special)", 130),
        ("Toughness", "Fragile", 65),
    ]


def test_bulky_and_physical_pokemon_read_differently():
    assert describe(BLISSEY, S).summary == (
        "Slow and doesn’t hit very hard with special moves. Very hard to knock out."
    )
    assert describe(GARCHOMP, S).summary == (
        "Fast and hits very hard with physical moves. Hard to knock out."
    )


def test_close_attack_stats_read_as_mixed():
    mixed = f.mon("mixed", "normal", 80, 100, 80, 95, 80, 85)

    assert describe(mixed, S).summary == "Fairly quick and hits decently with both kinds of moves."
    assert describe(mixed, S).glance[1].word == "Decent hitter (mixed)"


def test_weak_to_lists_quadruple_weaknesses_first():
    chart = f.chart()
    scizor = f.mon("scizor", "bug steel", 70, 130, 100, 55, 80, 65)

    assert weak_to(scizor, chart) == [("fire", 4.0)]
    assert weak_to(GENGAR, chart) == [("ground", 2.0), ("ghost", 2.0), ("psychic", 2.0), ("dark", 2.0)]


def test_legality_explains_bans_and_bst_caps():
    season = f.season()

    assert legality(MEWTWO, season) == (
        False, "Can’t be used in Season 1: legendary Pokémon are banned.",
    )
    assert legality(GARCHOMP, season) == (
        True, "Counts toward the over-550 (max 1), over-500 (max 2) and over-450 (max 4) caps.",
    )
    assert legality(GENGAR, season) == (True, "Counts toward the over-450 cap (max 4).")
    assert legality(HAUNTER, season) == (True, "Under every BST cap, so it fits any team.")
