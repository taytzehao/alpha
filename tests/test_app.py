from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app.py"


def test_app_boots_on_pokedex_page():
    at = AppTest.from_file(str(APP)).run()

    assert not at.exception
    assert at.title[0].value == "Pokédex"
