"""Which PokéLeague screen is showing, and the session state behind it.

The page has five screens in one Streamlit page: the league (default), new
league, team builder, live battle and battle report. Canonical values live in
plain ``pl_*`` session keys, never widget keys: Streamlit drops a widget's state
in any run where the widget isn't drawn, and most widgets live on one screen.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import streamlit as st

from core.pokeleague.league import League
from ui.components import league_data

LEAGUE, NEW_LEAGUE, BUILDER, BATTLE, REPORT = "league", "new_league", "builder", "battle", "report"
TEAMS, BATTLES = "Teams", "Battles"
NOT_BUILT_YET = "Not built yet"


def init() -> None:
    ss = st.session_state
    if "pl_leagues" in ss:
        return
    reload()
    ss.pl_league = next(iter(ss.pl_leagues))
    ss.pl_screen = LEAGUE
    ss.pl_section = TEAMS
    ss.pl_picked = []


def reload() -> None:
    """Re-read every league from storage, after a change was saved."""
    leagues, sample = league_data.load_leagues()
    st.session_state.pl_leagues = {league.rules.season: league for league in leagues}
    st.session_state.pl_sample = sample


def leagues() -> dict[str, League]:
    return st.session_state.pl_leagues


def current() -> League:
    return leagues()[st.session_state.pl_league]


def is_sample() -> bool:
    return st.session_state.pl_sample


def screen() -> str:
    return st.session_state.pl_screen


def go(screen: str, **values: Any) -> None:
    """Switch screens. Use as a widget callback so the switch lands before the rerun."""
    if screen != st.session_state.pl_screen:
        st.session_state.pl_scroll_top = True
    st.session_state.pl_screen = screen
    st.session_state.update(values)


_SCROLL_TO_TOP = """<script>
for (const id of ["stMainBlockContainer", "stMain"]) {
  const el = window.parent.document.querySelector(`[data-testid="${id}"]`) || document.querySelector(`[data-testid="${id}"]`);
  if (el) el.scrollTop = 0;
}
</script>"""


def scroll_to_top_if_screen_changed() -> None:
    """Streamlit keeps the scroll position across reruns, so a new screen would
    open part-way down, with its back button out of sight."""
    if st.session_state.pop("pl_scroll_top", False):
        st.html(_SCROLL_TO_TOP, unsafe_allow_javascript=True)


def select_league(season: str) -> None:
    st.session_state.update(pl_league=season, pl_picked=[], pl_confirm_delete=None, pl_export=None)


# --- Toasts -------------------------------------------------------------------------


def notify(message: str, icon: str = ":material/check_circle:") -> None:
    """Show ``message`` as a toast at the end of this run (callbacks can't draw directly)."""
    st.session_state.setdefault("pl_toasts", []).append((message, icon))


def not_built(feature: str) -> None:
    notify(f"{NOT_BUILT_YET}: {feature}.", icon=":material/construction:")


@contextmanager
def stub_guard(feature: str) -> Iterator[None]:
    """Run a callback's call to a core seam; if it is still a stub, say so instead of crashing."""
    try:
        yield
    except NotImplementedError:
        not_built(feature)


def show_toasts() -> None:
    for message, icon in st.session_state.pop("pl_toasts", []):
        st.toast(message, icon=icon, duration="long")
