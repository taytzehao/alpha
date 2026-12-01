"""The results list on the search screen."""

from __future__ import annotations

import streamlit as st

from core.pokedex.filters import Filters
from core.pokedex.pokedex import STAT_SORTS, Results
from core.pokedex.pokemon import STAT_LABELS, Pokemon, display_name
from core.pokeleague.season import Season
from ui.theme import esc, type_chip


def result_note(p: Pokemon, results: Results) -> str:
    if results.sort == "similar":
        return f"{results.similarity[p.name]}% similar"
    if results.sort in STAT_SORTS:
        return f"{STAT_LABELS[results.sort]} {p.stats[results.sort]}"
    return f"Spe {p.stats['spe']} · BST {p.stats.bst}"


def summary_line(results: Results, filters: Filters) -> str:
    parts = [f"{len(results.pokemon)} Pokémon"]
    if filters.text.strip():
        parts.append(f"name contains “{filters.text.strip()}”")
    if results.sort == "similar":
        parts.append(f"most similar to {display_name(filters.like)} first")
    elif results.sort == "spe":
        parts.append("fastest first")
    elif results.sort in STAT_SORTS:
        parts.append(f"highest {STAT_LABELS[results.sort]} first")
    elif results.sort == "name":
        parts.append("A–Z")
    return " · ".join(parts)


def tappable(key: str, html: str, label: str) -> bool:
    """Content that is one big touch target: an invisible button covers it."""
    with st.container(key=f"tap_{key}", gap=None):
        st.html(html)
        return st.button(label, key=f"go_{key}", width="stretch")


def result_row(p: Pokemon, results: Results, season: Season) -> bool:
    banned = "" if season.is_legal(p) else (
        f'<span class="pl-badge pl-banned">Banned in {esc(season.id)}</span>'
    )
    sprite = f'<img src="{esc(p.sprite_url)}" alt="" loading="lazy">' if p.sprite_url else ""
    html = (
        f'<div class="pl-row">{sprite}<div class="who">'
        f'<div><span class="name">{esc(p.display_name)}</span>{banned}</div>'
        f'<div>{"".join(type_chip(t, tinted=False) for t in p.types)}</div></div>'
        f'<div class="right">{esc(result_note(p, results))}</div></div>'
    )
    return tappable(p.name, html, f"Open {p.display_name}")
