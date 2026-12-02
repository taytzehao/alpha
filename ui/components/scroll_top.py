"""Scroll back to the top when the page shows something new.

Streamlit keeps the scroll position when the same page reruns, so moving from
one Pokémon to a similar one would otherwise open halfway down.
"""

from functools import cache

import streamlit as st

_JS = """
export default function ({ data, parentElement }) {
  const host = parentElement.host || parentElement;
  if (host.dataset.shown === data) return;
  host.dataset.shown = data;
  document.querySelector('[data-testid="stMain"]')?.scrollTo(0, 0);
}
"""


@cache
def _component():
    return st.components.v2.component("pokeleague_scroll_top", js=_JS)


def scroll_to_top_on_change(value: str) -> None:
    _component()(key="scroll_top", data=value)
