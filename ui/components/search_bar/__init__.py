"""The smart search bar: a Streamlit v2 component mounted in the page (no iframe).

Python decides everything the bar shows (``bar_data``); the JavaScript only
draws it and reports events, which ``SearchSession.handle`` applies.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import cache
from pathlib import Path

import streamlit as st

from core.pokedex.pokedex import Pokedex
from core.pokedex.session import SearchSession

_DIR = Path(__file__).parent


def help_examples(dex: Pokedex) -> list[dict]:
    """Tappable examples for the "What you can search" panel."""
    tiers = dex.season.bst_tiers()
    season_examples = ["legal"] + ([f"bst<={tiers[0][2]}"] if tiers else [])
    rows = [
        ("Name", ["gengar"]),
        ("Type", ["fire", "ghost"]),
        ("Speed", ["fast", "slow"]),
        ("Role", ["bulky", "special attacker"]),
        ("Weakness", ["not weak to ice"]),
        (dex.season.name, season_examples),
        ("Similar", ["like gengar"]),
        ("Exact stats", ["spe>100", "atk>=120"]),
    ]
    return [{"category": c, "examples": x} for c, x in rows]


def bar_data(session: SearchSession, dex: Pokedex) -> dict:
    vocab = dex.vocabulary
    parsed = vocab.parse(session.query)
    suggestions = vocab.suggest(session.query)
    return {
        "tags": [{"id": i, "label": label} for i, label in session.tags(vocab)],
        "query": session.query,
        "input_version": session.input_version,
        "enter": (
            {"labels": [vocab.label(c) for c in parsed.clauses], "text": parsed.text}
            if parsed.clauses
            else None
        ),
        "suggestions": [{"label": s.label, "key": s.key} for s in suggestions.items],
        "replace": suggestions.replace,
        "placeholder": "Search a name or try “fast fire”",
        "help": help_examples(dex),
    }


@cache
def _component():
    return st.components.v2.component(
        "pokeleague_search_bar",
        css=(_DIR / "search_bar.css").read_text(),
        js=(_DIR / "search_bar.js").read_text(),
    )


def search_bar(*, key: str, data: dict, on_action: Callable[[], None]) -> None:
    """Mount the bar. ``on_action`` runs before the next rerun; read the event
    from ``st.session_state[key]["action"]``."""
    _component()(key=key, data=data, on_action_change=on_action)
