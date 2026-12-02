"""Whole-app checks with Streamlit's AppTest, on the real snapshot.

AppTest cannot type into the custom search bar, so these seed the search
session directly; the bar's own behaviour is covered by test_session.py.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core.pokedex.filters import Filters
from core.pokedex.session import SearchSession

APP = Path(__file__).resolve().parent.parent / "app.py"
POKEMON_PAGE = "ui/pages/pokemon.py"


def html(at):
    return "\n".join(e.proto.body for e in at.get("html"))


@pytest.fixture
def app():
    return AppTest.from_file(str(APP), default_timeout=30)


def open_pokemon(app, name):
    app.switch_page(POKEMON_PAGE)
    app.query_params["name"] = name
    return app.run()


def test_app_boots_on_pokedex_page_listing_every_species(app):
    app.run()

    assert not app.exception
    assert app.title[0].value == "Pokédex"
    assert "1025 Pokémon" in html(app)


def test_bottom_tabs_link_to_pokedex_and_pokeleague(app):
    app.run()

    assert [link.value for link in app.page_link] == ["Pokédex", "PokéLeague"]


def test_pokeleague_tab_renders_its_page(app):
    app.run()

    app.switch_page("ui/pages/pokeleague.py").run()

    assert not app.exception
    assert app.title[0].value == "PokéLeague"


def test_active_tab_follows_the_current_page(app):
    app.run()
    assert [link.value for link in app.get_by_key("phone-tab-active").page_link] == ["Pokédex"]

    app.switch_page("ui/pages/pokeleague.py").run()
    assert [link.value for link in app.get_by_key("phone-tab-active").page_link] == ["PokéLeague"]


def test_pokemon_pages_keep_the_pokedex_tab_active(app):
    open_pokemon(app, "gengar")

    assert [link.value for link in app.get_by_key("phone-tab-active").page_link] == ["Pokédex"]


def test_committed_tags_filter_the_results(app):
    app.session_state["search"] = SearchSession(
        filters=Filters(types=["ghost", "poison"], like="gengar")
    )
    app.run()

    assert "most similar to Gengar first" in html(app)
    labels = [b.label for b in app.button]
    assert labels[0] == "Open Haunter"
    assert "Open Gengar" not in labels


def test_tapping_a_result_opens_its_page(app):
    app.session_state["search"] = SearchSession(query="gengar")
    app.run()
    app.button(key="go_gengar").click().run()

    assert not app.exception
    assert "Fast and hits very hard with special moves" in html(app)


def test_pokemon_page_puts_casual_info_before_competitive_details(app):
    open_pokemon(app, "gengar")
    page = html(app)

    assert not app.exception
    assert page.index("At a glance") < page.index("Competitive details")
    assert "#0094" in page
    assert "Counts toward the over-450 cap (max 4)." in page
    assert "Cursed Body" in page
    assert [b.label for b in app.button][1:4] == ["Open Haunter", "Open Naganadel", "Open Gastly"]
    assert app.dataframe[0].value["Move"].str.contains("Shadow Ball").any()


def test_add_to_team_toggles_and_banned_pokemon_cannot_be_added(app):
    open_pokemon(app, "gengar")
    next(b for b in app.button if b.label == "Add to my team").click().run()
    assert app.session_state["team"] == ["gengar"]
    assert any(b.label == "Remove from my team" for b in app.button)

    open_pokemon(app, "mewtwo")
    assert not any(b.label == "Add to my team" for b in app.button)
    assert "Banned Pokémon can’t be added to a Season 1 team." in html(app)


def test_find_like_starts_a_like_search(app):
    open_pokemon(app, "gengar")
    next(b for b in app.button if b.label.startswith("Find Pokémon like")).click().run()

    assert app.session_state["search"].filters.like == "gengar"
    assert "most similar to Gengar first" in html(app)


def test_unknown_pokemon_shows_a_way_back(app):
    open_pokemon(app, "missingno")

    assert app.title[0].value == "Pokémon not found"
