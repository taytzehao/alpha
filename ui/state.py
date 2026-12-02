"""Shared app state: one Pokédex per process, one search session per browser tab."""

from __future__ import annotations

import streamlit as st

from core.pokedex.pokedex import Pokedex
from core.pokedex.session import SearchSession
from data.pokedex_store import load_pokedex

POKEDEX_PAGE = "ui/pages/pokedex.py"
POKEMON_PAGE = "ui/pages/pokemon.py"


@st.cache_resource
def pokedex() -> Pokedex:
    """Loaded from the SQLite snapshot once per server process, then shared."""
    return load_pokedex()


def search_session() -> SearchSession:
    if "search" not in st.session_state:
        st.session_state.search = SearchSession()
    return st.session_state.search


def team() -> list[str]:
    if "team" not in st.session_state:
        st.session_state.team = []
    return st.session_state.team


def open_pokemon(name: str) -> None:
    st.switch_page(POKEMON_PAGE, query_params={"name": name})
