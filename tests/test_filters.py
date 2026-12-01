from functools import partial

from core.pokedex.filters import Clause, Filters, apply, clauses_of, matches, parse_bounds, remove
from tests import factories as f
from tests.factories import ALAKAZAM, BLISSEY, GARCHOMP, GENGAR, MEWTWO, SPIRITOMB

match = partial(matches, chart=f.chart(), settings=f.settings(), season=f.season())


def test_apply_adds_clauses_without_duplicates_or_mutating_input():
    start = Filters()
    out = apply(start, [
        Clause("type", "ghost"), Clause("type", "ghost"),
        Clause("min", 100, stat="spe"), Clause("legal", True), Clause("like", "gengar"),
    ])

    assert out.types == ["ghost"]
    assert out.min == {"spe": 100}
    assert out.legal and out.like == "gengar"
    assert start == Filters()


def test_clauses_of_lists_tags_in_a_stable_order():
    filters = Filters(
        types=["ghost"], roles=["bulky"], min={"spe": 100}, max={"spe": 120},
        not_weak=["ground"], legal=True, like="gengar",
    )

    assert [c.id for c in clauses_of(filters)] == [
        "type:ghost", "role:bulky", "min:spe", "max:spe", "not_weak:ground", "legal", "like",
    ]


def test_remove_clears_only_that_tag():
    filters = Filters(types=["ghost", "poison"], min={"spe": 100}, max={"spe": 120}, legal=True)

    assert remove(filters, "min:spe").min == {}
    assert remove(filters, "min:spe").max == {"spe": 120}
    assert remove(filters, "type:poison").types == ["ghost"]
    assert remove(filters, "legal").legal is False


def test_text_matches_names_with_or_without_hyphens():
    mr_mime = f.mon("mr-mime", "psychic fairy", 40, 45, 65, 100, 120, 90)

    assert match(GENGAR, Filters(text="GEN"))
    assert match(mr_mime, Filters(text="mr mime"))
    assert not match(GENGAR, Filters(text="mime"))


def test_two_types_means_both():
    assert match(GENGAR, Filters(types=["ghost", "poison"]))
    assert not match(SPIRITOMB, Filters(types=["ghost", "poison"]))


def test_stat_bounds_include_bst():
    assert match(GENGAR, Filters(min={"spe": 110}))
    assert not match(GENGAR, Filters(min={"spe": 111}))
    assert match(GENGAR, Filters(max={"bst": 500}))
    assert not match(GENGAR, Filters(max={"bst": 499}))


def test_roles_use_config_thresholds():
    assert match(BLISSEY, Filters(roles=["bulky"]))
    assert not match(GENGAR, Filters(roles=["bulky"]))
    assert match(GENGAR, Filters(roles=["special"]))
    assert match(GARCHOMP, Filters(roles=["physical"]))
    assert not match(GARCHOMP, Filters(roles=["special"]))


def test_not_weak_to_uses_the_type_chart():
    assert not match(GENGAR, Filters(not_weak=["ground"]))
    assert match(SPIRITOMB, Filters(not_weak=["ghost"]))


def test_legal_drops_banned_pokemon():
    assert match(ALAKAZAM, Filters(legal=True))
    assert not match(MEWTWO, Filters(legal=True))


def test_like_excludes_the_pokemon_itself():
    assert not match(GENGAR, Filters(like="gengar"))
    assert match(ALAKAZAM, Filters(like="gengar"))


def test_parse_bounds_accepts_blanks_and_whole_numbers():
    mins, maxes, errors = parse_bounds({"spe": "100", "hp": " "}, {"spe": "", "bst": "500"})

    assert (mins, maxes, errors) == ({"spe": 100}, {"bst": 500}, {})


def test_parse_bounds_reports_bad_numbers_and_min_above_max():
    _, _, errors = parse_bounds({"spe": "fast", "atk": "120"}, {"hp": "1000", "atk": "100"})

    assert errors == {
        "spe": "Enter a number from 0 to 999",
        "hp": "Enter a number from 0 to 999",
        "atk": "Min is above max",
    }
