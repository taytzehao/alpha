"""PokéLeague: leagues (rulesets), the teams built under them, and their battles.

One page, five screens switched through session state: the league (default),
new league, team builder, live battle and battle report. The backend behind
them lives in ``core/pokeleague`` and is mostly stubs for now; the screens show
sample data and say "Not built yet" where a stub is hit.
"""

from pathlib import Path

import streamlit as st

from ui.components import battle_view, league_form, league_state, league_view, team_builder

STYLESHEET = Path(__file__).resolve().parent.parent / "components" / "pokeleague.css"

SCREENS = {
    league_state.LEAGUE: league_view.render,
    league_state.NEW_LEAGUE: league_form.render,
    league_state.BUILDER: team_builder.render,
    league_state.BATTLE: battle_view.render_live,
    league_state.REPORT: battle_view.render_report,
}

league_state.init()
st.html(f"<style>{STYLESHEET.read_text()}</style>")

screen = league_state.screen()
# The key lets the stylesheet tell screens apart (pushed screens hide the tab bar).
with st.container(key=f"pl-screen-{screen}"):
    SCREENS[screen]()
league_state.show_toasts()
league_state.scroll_to_top_if_screen_changed()
