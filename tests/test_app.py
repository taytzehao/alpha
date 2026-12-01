from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app.py"


def test_app_boots_on_pokedex_page():
    at = AppTest.from_file(str(APP)).run()

    assert not at.exception
    assert at.title[0].value == "Pokédex"


def test_bottom_tabs_link_to_pokedex_and_pokeleague():
    at = AppTest.from_file(str(APP)).run()

    assert [link.value for link in at.page_link] == ["Pokédex", "PokéLeague"]


def test_pokeleague_tab_renders_its_page():
    at = AppTest.from_file(str(APP)).run()

    at.switch_page("ui/pages/pokeleague.py").run()

    assert not at.exception
    assert at.title[0].value == "PokéLeague"


def test_active_tab_follows_the_current_page():
    at = AppTest.from_file(str(APP)).run()
    assert [link.value for link in at.get_by_key("phone-tab-active").page_link] == ["Pokédex"]

    at.switch_page("ui/pages/pokeleague.py").run()
    assert [link.value for link in at.get_by_key("phone-tab-active").page_link] == ["PokéLeague"]
