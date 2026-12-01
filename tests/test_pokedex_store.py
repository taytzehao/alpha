"""Reads the committed PokeAPI snapshot, so these double as data checks."""

from data.pokedex_store import load_learnset, load_pokemon, load_type_chart


def by_name():
    return {p.name: p for p in load_pokemon()}


def test_loads_one_default_form_per_species_in_dex_order():
    pokemon = load_pokemon()

    assert len(pokemon) == 1025
    assert [p.dex for p in pokemon[:3]] == [1, 2, 3]


def test_gengar_has_types_stats_abilities_and_artwork():
    gengar = by_name()["gengar"]

    assert gengar.dex == 94
    assert gengar.types == ("ghost", "poison")
    assert gengar.stats.values == (60, 65, 60, 130, 75, 110)
    assert [(a.name, a.hidden) for a in gengar.abilities] == [("cursed-body", False)]
    assert "Disabling" in gengar.abilities[0].effect
    assert gengar.artwork_url.endswith("/official-artwork/94.png")
    assert gengar.genus == "Shadow Pokémon"


def test_species_name_is_the_key_and_the_form_is_kept_for_export():
    giratina = by_name()["giratina"]

    assert giratina.form == "giratina-altered"
    assert giratina.legendary


def test_type_chart_covers_the_18_battle_types():
    chart = load_type_chart()

    assert len(chart.types) == 18
    assert "stellar" not in chart.types
    assert chart.multiplier("ground", ["ghost", "poison"]) == 2.0
    assert chart.multiplier("normal", ["ghost", "poison"]) == 0.0


def test_learnset_has_one_row_per_move_with_how_it_is_learned():
    moves = {m.name: m for m in load_learnset("gengar")}

    shadow_ball = moves["shadow-ball"]
    assert (shadow_ball.type, shadow_ball.damage_class) == ("ghost", "special")
    assert (shadow_ball.power, shadow_ball.accuracy) == (80, 100)
    assert shadow_ball.level == 30
    assert "machine" in shadow_ball.methods
    assert moves["hypnosis"].power is None
