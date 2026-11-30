"""PokéLeague entrypoint: ``streamlit run app.py``."""

import streamlit as st

st.set_page_config(page_title="PokéLeague", page_icon="⚔️", layout="centered")

pages = [
    st.Page("ui/pages/pokedex.py", title="Pokédex", icon="🔎", default=True),
    st.Page("ui/pages/team_builder.py", title="Team Builder", icon="🧩"),
    st.Page("ui/pages/battle.py", title="Battle", icon="⚔️"),
]

st.navigation(pages).run()
