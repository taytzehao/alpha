"""The "All filters" sheet: every filter in one place, editing a draft.

The sheet's widgets hold the draft. Opening the sheet copies the session's
filters into them; "Show N Pokémon" writes them back; closing with X just
drops them, because they are re-seeded the next time the sheet opens.
"""

from __future__ import annotations

import streamlit as st

from core.pokedex.filters import BOUND_KEYS, Filters, parse_bounds
from core.pokedex.pokedex import Pokedex
from core.pokedex.pokemon import STAT_LABELS, display_name
from core.pokedex.session import SearchSession

KEY = "sheet_"
SORTS = {
    "auto": "Best match",
    "dex": "Pokédex number",
    "name": "Name",
    "spe": "Speed",
    "bst": "BST",
    "atk": "Attack",
    "spa": "Sp. Atk",
    "def": "Defense",
    "spd": "Sp. Def",
    "hp": "HP",
}


def _seed(draft: Filters) -> None:
    ss = st.session_state
    ss[KEY + "text"] = draft.text
    ss[KEY + "types"] = list(draft.types)
    ss[KEY + "roles"] = list(draft.roles)
    ss[KEY + "not_weak"] = list(draft.not_weak)
    for k in BOUND_KEYS:
        ss[f"{KEY}min_{k}"] = str(draft.min.get(k, ""))
        ss[f"{KEY}max_{k}"] = str(draft.max.get(k, ""))
    ss[KEY + "legal"] = draft.legal
    ss[KEY + "like"] = draft.like or ""
    ss[KEY + "sort"] = draft.sort
    ss[KEY + "error"] = ""


def open_filter_sheet(dex: Pokedex, session: SearchSession) -> None:
    _seed(session.draft(dex.vocabulary))
    st.session_state.filter_sheet_open = True


def _read() -> tuple[Filters, dict[str, str]]:
    ss = st.session_state
    mins, maxes, errors = parse_bounds(
        {k: ss[f"{KEY}min_{k}"] for k in BOUND_KEYS},
        {k: ss[f"{KEY}max_{k}"] for k in BOUND_KEYS},
    )
    draft = Filters(
        text=ss[KEY + "text"].strip(),
        types=list(ss[KEY + "types"]),
        roles=list(ss[KEY + "roles"]),
        not_weak=list(ss[KEY + "not_weak"]),
        min=mins,
        max=maxes,
        legal=ss[KEY + "legal"],
        like=ss[KEY + "like"] or None,
        sort=ss[KEY + "sort"],
    )
    return draft, errors


def _pick_tier(tiers) -> None:
    label = st.session_state[KEY + "tier"]
    lo, hi = next(((lo, hi) for t, lo, hi in tiers if t == label), (None, None))
    st.session_state[KEY + "min_bst"] = "" if lo is None else str(lo)
    st.session_state[KEY + "max_bst"] = "" if hi is None else str(hi)


def _section(title: str, note: str = "") -> None:
    st.markdown(f"**{title}**")
    if note:
        st.caption(note)


@st.dialog("All filters", width="medium")
def filter_sheet(dex: Pokedex, session: SearchSession) -> None:
    types = list(dex.chart.types)
    ss = st.session_state

    st.text_input("Name contains", key=KEY + "text", placeholder="gengar")

    _section("Type", "Must have every type you pick")
    st.pills("Type", types, key=KEY + "types", selection_mode="multi",
             format_func=str.capitalize, label_visibility="collapsed")

    _section("Role")
    st.pills("Role", list(dex.settings.roles), key=KEY + "roles", selection_mode="multi",
             format_func=lambda r: dex.settings.roles[r].label, label_visibility="collapsed")

    _section("Base stats", "Min and max. Leave blank for any.")
    _, errors = _read()
    for k in BOUND_KEYS:
        with st.container(horizontal=True, vertical_alignment="center", gap="small", wrap=False):
            st.markdown(STAT_LABELS[k], width=56)
            st.text_input(f"{STAT_LABELS[k]} minimum", key=f"{KEY}min_{k}",
                          placeholder="0", label_visibility="collapsed")
            st.text_input(f"{STAT_LABELS[k]} maximum", key=f"{KEY}max_{k}",
                          placeholder="any", label_visibility="collapsed")
        if k in errors:
            st.caption(f":red[{errors[k]}]")

    _section("Not weak to")
    st.pills("Not weak to", types, key=KEY + "not_weak", selection_mode="multi",
             format_func=str.capitalize, label_visibility="collapsed")

    season = dex.season
    caps = ", ".join(f"{c.max} over {c.over}" for c in season.tier_caps)
    _section(f"{season.name} rules")
    st.checkbox(f"Legal in {season.name} only", key=KEY + "legal")
    tiers = season.bst_tiers()
    if tiers:
        st.caption(f"BST tier. {season.name} allows at most {caps}.")
        current = (ss[f"{KEY}min_bst"], ss[f"{KEY}max_bst"])
        ss[KEY + "tier"] = next(
            (t for t, lo, hi in tiers
             if current == ("" if lo is None else str(lo), "" if hi is None else str(hi))),
            None,
        )
        st.pills("BST tier", [t for t, _, _ in tiers], key=KEY + "tier",
                 on_change=_pick_tier, args=(tiers,), label_visibility="collapsed")

    names = [p.name for p in dex.pokemon]
    st.selectbox("Similar to", ["", *names], key=KEY + "like",
                 format_func=lambda n: display_name(n) if n else "Anyone")
    st.selectbox("Sort by", list(SORTS), key=KEY + "sort", format_func=SORTS.get)

    draft, errors = _read()
    count = len(dex.search(draft).pokemon)
    if ss[KEY + "error"]:
        st.error(ss[KEY + "error"])

    with st.container(horizontal=True):
        st.button("Clear all", on_click=_seed, args=(Filters(),))
        if st.button(f"Show {count} Pokémon", type="primary", width="stretch"):
            if errors:
                ss[KEY + "error"] = "Fix the stats marked in red first."
                st.rerun(scope="fragment")
            session.apply_sheet(draft)
            st.rerun()
