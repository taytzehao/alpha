from core.pokedex.filters import Filters
from core.pokedex.pokedex import Pokedex
from core.pokedex.similarity import most_similar, similarity
from tests import factories as f
from tests.factories import ALAKAZAM, BLISSEY, GARCHOMP, GENGAR, HAUNTER, MEWTWO, MISMAGIUS

POOL = [ALAKAZAM, GENGAR, HAUNTER, MISMAGIUS, GARCHOMP, BLISSEY, MEWTWO]
DEX = Pokedex(POOL, chart=f.chart(), settings=f.settings(), season=f.season())


def names(results):
    return [p.name for p in results.pokemon]


def test_similarity_mixes_stat_closeness_and_shared_types():
    s = f.settings()

    assert similarity(GENGAR, GENGAR, s) == 100
    assert similarity(GENGAR, HAUNTER, s) == 83
    assert similarity(GENGAR, MISMAGIUS, s) == 65
    assert similarity(GENGAR, ALAKAZAM, s) == 51


def test_most_similar_skips_the_pokemon_itself():
    ranked = most_similar(GENGAR, POOL, f.settings(), n=3)

    assert [(p.name, score) for p, score in ranked] == [
        ("haunter", 83), ("mismagius", 65), ("alakazam", 51),
    ]


def test_no_filters_lists_everything_in_dex_order():
    assert names(DEX.search(Filters())) == [
        "alakazam", "haunter", "gengar", "mewtwo", "blissey", "mismagius", "garchomp",
    ]


def test_like_sorts_by_similarity_and_reports_scores():
    results = DEX.search(Filters(like="gengar", types=["ghost"]))

    assert results.sort == "similar"
    assert names(results) == ["haunter", "mismagius"]
    assert results.similarity == {"haunter": 83, "mismagius": 65}


def test_name_search_puts_names_that_start_with_the_text_first():
    pool = [f.mon("magmar", "fire", *[50] * 6, dex=126), f.mon("magby", "fire", *[50] * 6, dex=240),
            f.mon("pumag", "fire", *[50] * 6, dex=1)]
    dex = Pokedex(pool, chart=f.chart(), settings=f.settings(), season=f.season())

    assert names(dex.search(Filters(text="mag"))) == ["magmar", "magby", "pumag"]


def test_stat_sort_is_highest_first():
    results = DEX.search(Filters(sort="spe"))

    assert names(results)[:3] == ["mewtwo", "alakazam", "gengar"]


def test_name_sort_is_alphabetical():
    assert names(DEX.search(Filters(sort="name")))[:2] == ["alakazam", "blissey"]


def test_similar_ranks_related_pokemon_for_the_pokemon_page():
    assert [p.name for p, _ in DEX.similar(GENGAR, n=2)] == ["haunter", "mismagius"]
