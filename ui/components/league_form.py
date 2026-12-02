"""New league: set the rules with a form, or upload (or paste) a rules JSON file.

Both paths end in ``core.pokeleague.rules``, so the form and the file get the
same checks and the same error messages.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

import streamlit as st

from core.pokeleague.league import DEFAULT_SEASON, create_league
from core.pokeleague.rules import BAN_CATEGORIES, LeagueRules, RulesError, parse_rules, parse_rules_json
from ui.components import league_data
from ui.components import league_state as state
from ui.components import league_widgets as w

FORM, UPLOAD = "Fill in a form", "Upload JSON"


def _template() -> LeagueRules:
    """The form starts from the default league's rules."""
    leagues = state.leagues()
    return (leagues.get(DEFAULT_SEASON) or next(iter(leagues.values()))).rules


def _next_season_id() -> str:
    n = len(state.leagues()) + 1
    while f"S{n}" in state.leagues():
        n += 1
    return f"S{n}"


def _method() -> str:
    # The tab's state only arrives once the browser reports it; the form tab is the default.
    return st.session_state.get("nl_method") or FORM


def open_new_league() -> None:
    """Callback: show the new-league screen with a fresh draft."""
    ss = st.session_state
    template = _template()
    ss.update(
        nl_name="",
        nl_season=_next_season_id(),
        nl_team_size=template.team_size,
        nl_max_moves=template.max_moves,
        nl_categories=list(template.banned_categories),
        nl_banned_pokemon=[],
        nl_banned_moves=[],
        nl_json="",
        pl_nl_caps=list(range(len(template.tier_caps))),
        pl_nl_next_cap=len(template.tier_caps),
        pl_nl_errors=[],
    )
    for i, cap in enumerate(template.tier_caps):
        ss[f"cap_{i}_max"] = cap.max
        ss[f"cap_{i}_bst"] = cap.bst_over
    state.go(state.NEW_LEAGUE)


def _draft() -> dict[str, Any]:
    """The form's values in the rules JSON shape, unchecked."""
    ss = st.session_state
    return {
        "season": ss.nl_season,
        "name": ss.nl_name,
        "team_size": ss.nl_team_size,
        "max_moves": ss.nl_max_moves,
        "banned_categories": list(ss.nl_categories or []),
        "banned_pokemon": list(ss.nl_banned_pokemon),
        "banned_moves": list(ss.nl_banned_moves),
        "tier_caps": [{"bst_over": ss[f"cap_{i}_bst"], "max": ss[f"cap_{i}_max"]} for i in ss.pl_nl_caps],
    }


# --- Callbacks --------------------------------------------------------------------------


def _add_cap() -> None:
    ss = st.session_state
    cap = ss.pl_nl_next_cap
    ss.update({f"cap_{cap}_max": 1, f"cap_{cap}_bst": 500, "pl_nl_next_cap": cap + 1})
    ss.pl_nl_caps = [*ss.pl_nl_caps, cap]


def _remove_cap(cap: int) -> None:
    st.session_state.pl_nl_caps = [c for c in st.session_state.pl_nl_caps if c != cap]


def _load_file() -> None:
    upload = st.session_state.nl_upload
    if upload is not None:
        st.session_state.nl_json = upload.getvalue().decode("utf-8", errors="replace")


def _fill_template() -> None:
    st.session_state.nl_json = json.dumps(asdict(_template()), indent=2)


def _create() -> None:
    ss = st.session_state
    ss.pl_nl_errors = []
    try:
        rules = parse_rules_json(ss.nl_json) if _method() == UPLOAD else parse_rules(_draft())
        create_league(rules)
    except NotImplementedError:
        state.not_built("creating leagues")
        return
    except RulesError as error:
        ss.pl_nl_errors = error.errors
        return
    state.reload()
    state.select_league(rules.season)
    state.go(state.LEAGUE, pl_section=state.TEAMS)
    state.notify(f"Created {rules.name}. Build a team to get started.")


# --- Screen --------------------------------------------------------------------------------


def render() -> None:
    w.app_bar(
        "New league",
        "Rules for a new season",
        back_label="Back",
        back_key="nl_back",
        on_back=state.go,
        args=(state.LEAGUE,),
    )
    st.caption(
        "A league is a ruleset. Teams are built and battle under its rules. The form starts "
        f"from {_template().name}'s rules, so change only what's different."
    )
    if errors := st.session_state.pl_nl_errors:
        st.error("**Fix these and try again**\n" + w.bullets(errors), icon=":material/error:")

    form_tab, upload_tab = st.tabs([FORM, UPLOAD], key="nl_method", on_change="rerun")
    with form_tab:
        _form()
    with upload_tab:
        _upload()

    with w.action_bar(), st.container(horizontal=True):
        st.button("Cancel", key="nl_cancel", on_click=state.go, args=(state.LEAGUE,))
        st.button(
            "Create league",
            type="primary",
            key="nl_create",
            width="stretch",
            disabled=_method() == UPLOAD and not st.session_state.nl_json.strip(),
            on_click=_create,
        )


def _form() -> None:
    with st.container(border=True):
        st.markdown("**Basics**")
        st.text_input("League name", key="nl_name", placeholder="e.g. Season 2")
        st.text_input("Season ID", key="nl_season", help="Short ID written into exported team files.")

    with st.container(border=True):
        st.markdown("**Team**")
        with st.container(horizontal=True):
            st.number_input("Team size", min_value=1, max_value=6, step=1, key="nl_team_size")
            st.number_input("Moves per Pokémon", min_value=1, max_value=4, step=1, key="nl_max_moves")

    with st.container(border=True):
        st.markdown("**Bans**")
        st.pills("Categories", BAN_CATEGORIES, selection_mode="multi", key="nl_categories")
        pokemon, sample = league_data.pokemon_options()
        moves, _ = league_data.move_options()
        st.multiselect(
            "Pokémon",
            [p.name for p in pokemon],
            key="nl_banned_pokemon",
            format_func=w.display_name,
            accept_new_options=True,
            placeholder="None banned. Add one…",
        )
        st.multiselect(
            "Moves",
            [m.name for m in moves],
            key="nl_banned_moves",
            format_func=w.display_name,
            accept_new_options=True,
            placeholder="None banned. Add one…",
        )
        if sample:
            st.caption(
                ":material/science: Sample options. The Pokémon catalog isn't built yet, "
                "so type any other name you want to ban."
            )

    with st.container(border=True):
        st.markdown("**Tier caps**")
        st.caption("Each cap counts every team member whose base-stat total (BST) is above the number.")
        for cap in st.session_state.pl_nl_caps:
            with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
                st.number_input("At most", min_value=0, max_value=6, step=1, key=f"cap_{cap}_max")
                st.number_input("over BST", min_value=0, step=10, key=f"cap_{cap}_bst")
                st.button(
                    "",
                    icon=":material/close:",
                    key=f"cap_{cap}_remove",
                    help="Remove this cap",
                    on_click=_remove_cap,
                    args=(cap,),
                )
        if not st.session_state.pl_nl_caps:
            st.caption("No tier caps: any mix of Pokémon is allowed.")
        st.button("Add a cap", icon=":material/add:", key="nl_add_cap", on_click=_add_cap)

    with st.expander("Preview rules.json", icon=":material/data_object:"):
        st.caption("Updates as you fill in the form.")
        st.code(json.dumps(_draft(), indent=2), language="json")


def _upload() -> None:
    st.file_uploader(
        "Choose a rules file",
        type="json",
        key="nl_upload",
        on_change=_load_file,
        help="A .json file in the same shape the form produces.",
    )
    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown("**Or paste the rules JSON**")
        st.space("stretch")
        st.button(f"Start from {_template().name}", type="tertiary", key="nl_template", on_click=_fill_template)
    st.text_area(
        "Rules JSON",
        key="nl_json",
        height=240,
        placeholder='{ "season": "S2", "name": "Season 2" }',
        label_visibility="collapsed",
    )
    _upload_check(st.session_state.nl_json)


def _upload_check(text: str) -> None:
    if not text.strip():
        st.caption("Only `season` and `name` are required. Anything left out has no restriction.")
        return
    try:
        rules = parse_rules_json(text)
    except NotImplementedError:
        st.caption(f":material/construction: {state.NOT_BUILT_YET}: checking rules files.")
        return
    except RulesError as error:
        st.error("**This file can't be used yet**\n" + w.bullets(error.errors), icon=":material/error:")
        return
    st.success(f"Ready to create **{rules.name}** ({rules.season})", icon=":material/check_circle:")
    st.markdown(w.bullets(w.rule_lines(rules)))
