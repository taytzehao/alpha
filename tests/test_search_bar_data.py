from core.pokedex.pokedex import Pokedex
from core.pokedex.session import SearchSession
from tests import factories as f
from tests.factories import GENGAR, HAUNTER
from ui.components.search_bar import bar_data

DEX = Pokedex([GENGAR, HAUNTER], chart=f.chart(), settings=f.settings(), season=f.season())


def test_bar_shows_committed_tags_and_an_enter_preview_for_typed_words():
    s = SearchSession()
    s.commit(DEX.vocabulary, "ghost")
    s.type("fast gen")

    data = bar_data(s, DEX)

    assert data["tags"] == [{"id": "type:ghost", "label": "Type: Ghost"}]
    assert data["enter"] == {"labels": ["Speed ≥ 100"], "text": "gen"}
    assert data["query"] == "fast gen"


def test_bar_suggests_completions_for_the_last_words():
    s = SearchSession()
    s.type("not weak to gr")

    data = bar_data(s, DEX)

    assert [x["label"] for x in data["suggestions"]] == ["Not weak to Ground", "Not weak to Grass"]
    assert data["replace"] == 4
    assert data["enter"] is None


def test_help_examples_follow_the_season_caps():
    season_row = next(h for h in bar_data(SearchSession(), DEX)["help"] if h["category"] == "Season 1")

    assert season_row["examples"] == ["legal", "bst<=450"]
