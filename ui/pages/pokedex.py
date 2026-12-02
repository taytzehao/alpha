"""Search screen: smart search bar, filter sheet and results."""

import streamlit as st

from ui.components.filter_sheet import filter_sheet, open_filter_sheet
from ui.components.results import result_row, summary_line
from ui.components.search_bar import bar_data, search_bar
from ui.state import open_pokemon, pokedex, search_session
from ui.theme import esc, inject_css

PAGE_SIZE = 30

dex = pokedex()
session = search_session()
inject_css()


def on_bar_action() -> None:
    event = st.session_state["search_bar"]["action"]
    if not event:
        return
    st.session_state.result_limit = PAGE_SIZE
    if session.handle(dex.vocabulary, event) == "open_filters":
        open_filter_sheet(dex, session)


with st.container(horizontal=True, vertical_alignment="bottom"):
    st.title("Pokédex", width="stretch")
    st.html(f'<p class="pl-muted">{esc(dex.season.name)} rules</p>', width="content")

search_bar(key="search_bar", data=bar_data(session, dex), on_action=on_bar_action)

if st.session_state.pop("filter_sheet_open", False):
    filter_sheet(dex, session)

filters = session.effective(dex.vocabulary)
results = dex.search(filters)
limit = st.session_state.get("result_limit", PAGE_SIZE)

st.html(f'<p class="pl-muted">{esc(summary_line(results, filters))}</p>')

if not results.pokemon:
    hint = (
        "Pick a suggestion above, or keep typing a name."
        if filters.text and bar_data(session, dex)["suggestions"]
        else "Remove a tag, or try fast, fire or like gengar."
    )
    nothing = f"Nothing matches “{filters.text}”." if filters.text else "Nothing matches."
    st.html(f'<p class="pl-muted">{esc(nothing)} {esc(hint)}</p>')

with st.container(key="results", gap=None):
    for p in results.pokemon[:limit]:
        if result_row(p, results, dex.season):
            open_pokemon(p.name)

if len(results.pokemon) > limit:
    more = len(results.pokemon) - limit
    if st.button(f"Show {min(more, PAGE_SIZE)} more of {more}", width="stretch"):
        st.session_state.result_limit = limit + PAGE_SIZE
        st.rerun()
