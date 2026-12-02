from core.pokedex.filters import Filters
from core.pokedex.pokedex import Pokedex
from tests import factories as f
from tests.factories import GENGAR, HAUNTER, MEWTWO
from ui.components.results import result_note, summary_line

DEX = Pokedex([GENGAR, HAUNTER, MEWTWO], chart=f.chart(), settings=f.settings(), season=f.season())


def test_note_shows_similarity_when_sorted_by_like():
    results = DEX.search(Filters(like="gengar"))

    assert result_note(HAUNTER, results) == "83% similar"
    assert summary_line(results, Filters(like="gengar")) == "2 Pokémon · most similar to Gengar first"


def test_note_shows_the_sorted_stat():
    results = DEX.search(Filters(sort="spe"))

    assert result_note(GENGAR, results) == "Speed 110"
    assert summary_line(results, Filters(sort="spe")) == "3 Pokémon · fastest first"


def test_default_note_and_name_search_summary():
    results = DEX.search(Filters(text="g"))

    assert result_note(GENGAR, results) == "Spe 110 · BST 500"
    assert summary_line(results, Filters(text="g")) == "1 Pokémon · name contains “g”"
