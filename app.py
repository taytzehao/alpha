"""PokéLeague entrypoint: ``streamlit run app.py``."""

import streamlit as st

from ui.components.phone_shell import render_phone_shell

st.set_page_config(page_title="PokéLeague", page_icon="⚔️", layout="centered")

pokedex = st.Page("ui/pages/pokedex.py", title="Pokédex", icon=":material/menu_book:", default=True)
pages = [
    pokedex,
    st.Page("ui/pages/pokeleague.py", title="PokéLeague", icon=":material/trophy:"),
]
# Each Pokémon page is /pokemon?name=<species>. It is reached from results,
# so it has no tab of its own and keeps the Pokédex tab lit.
pokemon = st.Page("ui/pages/pokemon.py", title="Pokémon", url_path="pokemon")

current = st.navigation([*pages, pokemon], position="hidden")
render_phone_shell(pages, pokedex if current.url_path == pokemon.url_path else current)
current.run()
