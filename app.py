"""PokéLeague entrypoint: ``streamlit run app.py``."""

import streamlit as st

from ui.components.phone_shell import render_phone_shell

st.set_page_config(page_title="PokéLeague", page_icon="⚔️", layout="centered")

pages = [
    st.Page("ui/pages/pokedex.py", title="Pokédex", icon=":material/menu_book:", default=True),
    st.Page("ui/pages/pokeleague.py", title="PokéLeague", icon=":material/trophy:"),
]

current = st.navigation(pages, position="hidden")
render_phone_shell(pages, current)
current.run()
