import streamlit as st

st.title(st.query_params.get("name", "Pokémon"))
