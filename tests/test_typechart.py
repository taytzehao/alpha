from core.pokedex.typechart import TypeChart

CHART = TypeChart(
    {
        ("ground", "poison"): 2.0,
        ("psychic", "poison"): 2.0,
        ("ghost", "ghost"): 2.0,
        ("dark", "ghost"): 2.0,
        ("normal", "ghost"): 0.0,
        ("fighting", "ghost"): 0.0,
        ("bug", "poison"): 0.5,
        ("bug", "ghost"): 0.5,
        ("poison", "poison"): 0.5,
        ("ghost", "psychic"): 2.0,
        ("poison", "grass"): 2.0,
    },
    types=["normal", "fighting", "poison", "ground", "bug", "ghost", "psychic", "dark", "grass"],
)


def test_missing_pairs_are_neutral_and_dual_types_multiply():
    assert CHART.multiplier("ground", ["ghost", "poison"]) == 2.0
    assert CHART.multiplier("bug", ["ghost", "poison"]) == 0.25
    assert CHART.multiplier("normal", ["ghost", "poison"]) == 0.0
    assert CHART.multiplier("grass", ["ghost", "poison"]) == 1.0


def test_weaknesses_list_types_that_hit_for_double_or_more():
    assert CHART.weaknesses(["ghost", "poison"]) == ["ground", "ghost", "psychic", "dark"]


def test_damage_taken_groups_non_neutral_types_by_multiplier():
    assert CHART.damage_taken(["ghost", "poison"]) == {
        2.0: ["ground", "ghost", "psychic", "dark"],
        0.25: ["bug"],
        0.5: ["poison"],
        0.0: ["normal", "fighting"],
    }


def test_strong_against_lists_types_its_own_types_hit_for_double():
    assert CHART.strong_against(["ghost", "poison"]) == ["ghost", "psychic", "grass"]
