"""Reads the committed PokeAPI snapshot, so these double as data checks."""

from data.pokedex_store import load_final_evolutions, load_learnset, load_learnsets, load_pokemon, load_type_chart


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


def test_learned_moves_carry_priority_and_hit_counts():
    dragapult = {m.name: m for m in load_learnset("dragapult")}
    dragonite = {m.name: m for m in load_learnset("dragonite")}

    assert (dragapult["dragon-darts"].min_hits, dragapult["dragon-darts"].max_hits) == (2, 2)
    assert dragonite["extreme-speed"].priority == 2
    assert dragonite["earthquake"].min_hits is None


def test_final_evolutions_are_species_nothing_evolves_from():
    final = load_final_evolutions()

    assert len(final) == 568
    assert {"garchomp", "dragapult", "tauros"} <= final
    assert not {"gible", "gabite", "dreepy"} & final


def test_every_learnset_loads_in_one_go_keyed_by_species():
    learnsets = load_learnsets()

    assert len(learnsets) == 1025
    assert learnsets["gengar"] == load_learnset("gengar")
    assert learnsets["giratina"] == load_learnset("giratina")


def test_load_pokedex_wires_data_config_and_season_together():
    from data.pokedex_store import load_pokedex

    dex = load_pokedex()

    assert dex.get("gengar").types == ("ghost", "poison")
    assert dex.season.id == "S1"
    assert dex.vocabulary.parse("like gengar fast").text == ""
    assert not dex.season.is_legal(dex.get("iron-valiant"))
