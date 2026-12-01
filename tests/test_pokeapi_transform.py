import json
from pathlib import Path

import pytest

from data.pokeapi_transform import (
    ability_rows,
    english,
    evolution_rows,
    move_rows,
    nature_rows,
    pokemon_rows,
    species_rows,
    type_rows,
    url_id,
)

FIXTURES = Path(__file__).parent / "fixtures" / "pokeapi"


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


def test_url_id_reads_the_trailing_id():
    assert url_id("https://pokeapi.co/api/v2/pokemon-species/445/") == 445


def test_english_takes_the_latest_english_entry_and_collapses_whitespace():
    entries = [
        {"text": "old\ntext", "language": {"name": "en"}},
        {"text": "japanese", "language": {"name": "ja"}},
        {"text": "new\x0ctext  here", "language": {"name": "en"}},
    ]

    assert english(entries, "text") == "new text here"
    assert english([], "text") is None


class TestPokemon:
    @pytest.fixture
    def rows(self):
        return pokemon_rows(fixture("pokemon_445"))

    def test_base_stats_and_bst(self, rows):
        (garchomp,) = rows["pokemon"]
        assert garchomp["id"] == 445
        assert garchomp["name"] == "garchomp"
        assert garchomp["species_id"] == 445
        assert garchomp["is_default"] == 1
        stats = [garchomp[s] for s in ("hp", "attack", "defense", "special_attack", "special_defense", "speed")]
        assert stats == [108, 130, 95, 80, 85, 102]
        assert garchomp["bst"] == 600

    def test_size_and_sprites(self, rows):
        (garchomp,) = rows["pokemon"]
        assert (garchomp["height_dm"], garchomp["weight_hg"]) == (19, 950)
        assert garchomp["sprite_url"].endswith("/sprites/pokemon/445.png")
        assert garchomp["artwork_url"].endswith("/official-artwork/445.png")

    def test_types_in_slot_order(self, rows):
        assert rows["pokemon_type"] == [
            {"pokemon_id": 445, "slot": 1, "type_id": 16},
            {"pokemon_id": 445, "slot": 2, "type_id": 5},
        ]

    def test_abilities_mark_the_hidden_one(self, rows):
        assert rows["pokemon_ability"] == [
            {"pokemon_id": 445, "slot": 1, "ability_id": 8, "is_hidden": 0},
            {"pokemon_id": 445, "slot": 3, "ability_id": 24, "is_hidden": 1},
        ]

    def test_learnset_is_one_row_per_move_and_method_across_all_games(self, rows):
        learnset = {(r["move_id"], r["learn_method"]): r["level"] for r in rows["pokemon_move"]}

        assert len(learnset) == len(rows["pokemon_move"])
        assert set(learnset) >= {(89, "machine"), (200, "tutor")}
        assert {m for m, _ in learnset} == {14, 89, 91, 200, 406, 424}

    def test_learnset_keeps_the_lowest_level_up_level(self, rows):
        learnset = {(r["move_id"], r["learn_method"]): r["level"] for r in rows["pokemon_move"]}

        assert learnset[(91, "level-up")] == 40  # dig: 40, 42 or 52 depending on game
        assert learnset[(200, "level-up")] == 47
        assert learnset[(89, "machine")] is None


class TestSpecies:
    def test_flags_lineage_and_english_text(self):
        rows = species_rows(fixture("pokemon-species_445"))
        (garchomp,) = rows["species"]

        assert garchomp["id"] == 445
        assert garchomp["generation"] == 4
        assert (garchomp["is_legendary"], garchomp["is_mythical"], garchomp["is_baby"]) == (0, 0, 0)
        assert garchomp["evolves_from_species_id"] == 444
        assert garchomp["evolution_chain_id"] == 230
        assert garchomp["genus"] == "Mach Pokémon"
        assert garchomp["flavor_text"].startswith("It flies at speeds equal to a jet fighter plane.")
        assert (garchomp["color"], garchomp["shape"], garchomp["habitat"]) == ("blue", "upright", None)
        assert rows["species_egg_group"] == [
            {"species_id": 445, "egg_group": "monster"},
            {"species_id": 445, "egg_group": "dragon"},
        ]

    def test_base_of_a_chain_evolves_from_nothing(self):
        (gible,) = species_rows(fixture("pokemon-species_443"))["species"]

        assert gible["evolves_from_species_id"] is None


class TestMove:
    def test_damaging_move(self):
        rows = move_rows(fixture("move_424"))
        (fire_fang,) = rows["move"]

        assert fire_fang["name"] == "fire-fang"
        assert fire_fang["type_id"] == 10
        assert fire_fang["damage_class"] == "physical"
        assert (fire_fang["power"], fire_fang["accuracy"], fire_fang["pp"], fire_fang["priority"]) == (65, 95, 15, 0)
        assert fire_fang["generation"] == 4
        assert fire_fang["ailment"] == "burn"
        assert (fire_fang["ailment_chance"], fire_fang["flinch_chance"]) == (10, 10)
        assert fire_fang["short_effect"].startswith("Has a chance to burn")
        assert rows["move_stat_change"] == []

    def test_status_move_with_stat_changes(self):
        rows = move_rows(fixture("move_14"))
        (swords_dance,) = rows["move"]

        assert swords_dance["power"] is None
        assert swords_dance["damage_class"] == "status"
        assert rows["move_stat_change"] == [{"move_id": 14, "stat": "attack", "change": 2}]

    def test_move_without_meta(self):
        (shadow_rush,) = move_rows(fixture("move_10001"))["move"]

        assert shadow_rush["meta_category"] is None
        assert shadow_rush["ailment"] is None
        assert shadow_rush["pp"] is None


def test_ability_uses_english_effects():
    (rough_skin,) = ability_rows(fixture("ability_24"))["ability"]

    assert rough_skin["name"] == "rough-skin"
    assert rough_skin["generation"] == 3
    assert rough_skin["is_main_series"] == 1
    assert rough_skin["short_effect"] == "Damages attacking Pokémon for 1/8 their max HP on contact."


def test_type_efficacy_lists_attacking_multipliers_that_are_not_neutral():
    rows = type_rows(fixture("type_16"))

    assert rows["type"] == [{"id": 16, "name": "dragon", "generation": 1}]
    assert sorted(rows["type_efficacy"], key=lambda r: r["multiplier"]) == [
        {"attacking_type_id": 16, "defending_type_id": 18, "multiplier": 0.0},
        {"attacking_type_id": 16, "defending_type_id": 9, "multiplier": 0.5},
        {"attacking_type_id": 16, "defending_type_id": 16, "multiplier": 2.0},
    ]


class TestEvolution:
    def test_linear_chain_has_one_edge_per_stage(self):
        rows = evolution_rows(fixture("evolution-chain_230"))["evolution"]

        assert [(r["from_species_id"], r["to_species_id"], r["min_level"]) for r in rows] == [
            (443, 444, 24),
            (444, 445, 48),
        ]
        assert {r["chain_id"] for r in rows} == {230}
        assert {r["trigger"] for r in rows} == {"level-up"}

    def test_branching_chain_has_an_edge_per_branch(self):
        rows = evolution_rows(fixture("evolution-chain_67"))["evolution"]

        assert len(rows) == 8
        assert {r["from_species_id"] for r in rows} == {133}
        vaporeon = next(r for r in rows if r["to_species_id"] == 134)
        assert (vaporeon["trigger"], vaporeon["item"]) == ("use-item", "water-stone")


class TestNature:
    def test_neutral_nature_has_no_stat_changes(self):
        assert nature_rows(fixture("nature_1"))["nature"] == [
            {"id": 1, "name": "hardy", "increased_stat": None, "decreased_stat": None}
        ]

    def test_nature_records_raised_and_lowered_stats(self):
        assert nature_rows(fixture("nature_2"))["nature"] == [
            {"id": 2, "name": "bold", "increased_stat": "defense", "decreased_stat": "attack"}
        ]
