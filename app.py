"""PokéLeague entrypoint: ``streamlit run app.py``."""

import streamlit as st

st.set_page_config(page_title="PokéLeague", page_icon="⚔️", layout="centered")

pokedex = st.Page("ui/pages/pokedex.py", title="Pokédex", icon="🔎", default=True)
menu = [
    pokedex,
    st.Page("ui/pages/team_builder.py", title="Team Builder", icon="🧩"),
    st.Page("ui/pages/battle.py", title="Battle", icon="⚔️"),
]
# Each Pokémon page is /pokemon?name=<species>. It is reached from results,
# so it is left out of the menu.
pokemon = st.Page("ui/pages/pokemon.py", title="Pokémon", url_path="pokemon")

page = st.navigation([*menu, pokemon], position="hidden")
with st.sidebar:
    for item in menu:
        st.page_link(item)
page.run()
