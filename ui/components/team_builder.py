"""Team builder: a team name, the AI button, one slot per member, and a status bar with Save."""

from __future__ import annotations

import streamlit as st

from core.pokeleague.catalog import PokemonOption
from core.pokeleague.league import save_team
from core.pokeleague.recommender import RecommenderError, recommend_team
from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import Team, TeamError, TeamMember, TierUsage, tier_usage, validate_team
from ui.components import league_data
from ui.components import league_state as state
from ui.components import league_widgets as w
from ui.components.league_data import NOT_BUILT


def _keys(slot: int) -> tuple[str, str, str]:
    return f"slot_{slot}_pokemon", f"slot_{slot}_ability", f"slot_{slot}_moves"


def open_builder(team: Team | None = None) -> None:
    """Callback: show the builder, empty or loaded with ``team`` to edit."""
    ss = st.session_state
    ss.pl_builder_editing = team.name if team else None
    ss.pl_builder_first_open = None if team else 0
    ss.builder_name = team.name if team else ""
    _load_slots(team, state.current().rules.team_size)
    state.go(state.BUILDER)


def _load_slots(team: Team | None, size: int) -> None:
    members = list(team.members) if team else []
    for slot in range(size):
        member = members[slot] if slot < len(members) else None
        pokemon, ability, moves = _keys(slot)
        st.session_state[pokemon] = member.pokemon if member else None
        st.session_state[ability] = member.ability if member else None
        st.session_state[moves] = list(member.moves) if member else []


def _team_from_slots(rules: LeagueRules) -> Team:
    ss = st.session_state
    members = []
    for slot in range(rules.team_size):
        pokemon, ability, moves = _keys(slot)
        if ss.get(pokemon):
            members.append(TeamMember(ss[pokemon], ss.get(ability) or "", tuple(ss.get(moves) or ())))
    return Team(name=ss.get("builder_name", ""), members=tuple(members))


# --- Callbacks -------------------------------------------------------------------------


def _ai_fill() -> None:
    rules = state.current().rules
    try:
        team = recommend_team(rules)
    except NotImplementedError:
        state.not_built("the team recommender")
        return
    except RecommenderError as error:
        state.notify(str(error), icon=":material/error:")
        return
    _load_slots(team, rules.team_size)
    if not st.session_state.builder_name.strip():
        st.session_state.builder_name = team.name


def _pick_pokemon(slot: int) -> None:
    """A new Pokémon in a slot starts with its first ability and no moves."""
    pokemon, ability, moves = _keys(slot)
    info = league_data.pokemon_info(st.session_state[pokemon])
    st.session_state[ability] = info.abilities[0] if info and info.abilities else None
    st.session_state[moves] = []


def _clear_slot(slot: int) -> None:
    pokemon, ability, moves = _keys(slot)
    st.session_state.update({pokemon: None, ability: None, moves: []})


def _save() -> None:
    league = state.current()
    team = _team_from_slots(league.rules)
    try:
        save_team(league.rules.season, team, replacing=st.session_state.pl_builder_editing)
    except NotImplementedError:
        state.not_built("saving teams")
        return
    except TeamError as error:
        state.notify("Can't save yet: " + " ".join(error.errors), icon=":material/error:")
        return
    state.reload()
    state.go(state.LEAGUE, pl_section=state.TEAMS, pl_picked=[])
    state.notify(f"Saved {team.name}.")


# --- Screen ------------------------------------------------------------------------------


def render() -> None:
    league = state.current()
    rules = league.rules
    editing = st.session_state.pl_builder_editing

    w.app_bar(
        f"Edit {editing}" if editing else "Build a team",
        rules.name,
        back_label=f"Back to {rules.name}",
        back_key="builder_back",
        on_back=state.go,
        args=(state.LEAGUE,),
    )
    st.text_input("Team name", key="builder_name", placeholder="e.g. Sandstorm")
    st.button(
        "AI: build the strongest team",
        icon=":material/auto_awesome:",
        key="builder_ai",
        width="stretch",
        on_click=_ai_fill,
    )
    st.caption(
        "Fills every slot with the strongest legal team for these rules, battle-tested against a practice "
        "pool. Takes up to half a minute; you can change anything afterwards."
    )
    with st.expander(f"{rules.name} rules", icon=":material/gavel:"):
        st.markdown(w.bullets(w.rule_lines(rules)))

    pokemon, sample = league_data.pokemon_options(rules)
    if sample:
        st.caption(
            ":material/science: Sample options. The Pokémon catalog isn't built yet, "
            "so slots offer only the sample teams' Pokémon."
        )
    for slot in range(rules.team_size):
        _slot(slot, rules, {p.name: p for p in pokemon})
    _status_bar(league.rules)


def _slot(slot: int, rules: LeagueRules, catalog: dict[str, PokemonOption]) -> None:
    ss = st.session_state
    pokemon_key, ability_key, moves_key = _keys(slot)
    chosen, ability, moves = ss.get(pokemon_key), ss.get(ability_key), ss.get(moves_key) or []

    title = w.display_name(chosen) if chosen else "Empty slot"
    lead = " · leads" if slot == 0 else ""
    detail = (
        f" :gray[{w.display_name(ability) if ability else 'No ability'} · {len(moves)}/{rules.max_moves} moves]"
        if chosen
        else ""
    )
    with st.expander(f"**{slot + 1}** {title}{lead}{detail}", expanded=slot == ss.pl_builder_first_open):
        names = list(catalog) + ([chosen] if chosen and chosen not in catalog else [])
        labels = {n: _pokemon_label(n, catalog.get(n)) for n in names}
        st.selectbox(
            "Pokémon",
            names,
            index=None,
            key=pokemon_key,
            format_func=labels.__getitem__,
            placeholder="Choose a Pokémon",
            on_change=_pick_pokemon,
            args=(slot,),
        )
        if not chosen:
            return
        info = catalog.get(chosen)
        if info:
            st.markdown(f"{w.type_badges(info.types)} :gray[BST {info.bst}]")

        abilities = list(info.abilities) if info else []
        abilities += [ability] if ability and ability not in abilities else []
        st.selectbox(
            "Ability",
            abilities,
            index=None,
            key=ability_key,
            format_func=w.display_name,
            placeholder="Choose an ability",
        )

        options, _ = league_data.move_options(chosen, rules)
        move_labels = {m.name: f"{w.display_name(m.name)} · {m.type} {m.power or '—'}" for m in options}
        move_labels |= {m: w.display_name(m) for m in moves if m not in move_labels}
        st.multiselect(
            "Moves",
            list(move_labels),
            key=moves_key,
            format_func=move_labels.__getitem__,
            max_selections=max(rules.max_moves, len(moves)),
            placeholder=f"Up to {rules.max_moves}",
        )
        st.button(
            "Clear slot",
            icon=":material/delete:",
            type="tertiary",
            key=f"clear_slot_{slot}",
            on_click=_clear_slot,
            args=(slot,),
        )


def _pokemon_label(name: str, info: PokemonOption | None) -> str:
    if info is None:
        return w.display_name(name)
    return f"{w.display_name(name)} · {'/'.join(info.types)} · BST {info.bst}"


def _cap_usage(usage: TierUsage) -> str:
    text = f"BST >{usage.cap.bst_over}: {usage.used}/{usage.cap.max}"
    return f":red[{text}]" if usage.used > usage.cap.max else text


def _status_bar(rules: LeagueRules) -> None:
    """Pinned to the bottom: tier caps used, legality, and Save."""
    team = _team_from_slots(rules)
    problems = league_data.check(validate_team, team, rules)
    usage = league_data.check(tier_usage, team, rules)

    with w.action_bar():
        if usage is NOT_BUILT:
            st.caption(f":material/construction: Tier caps: {state.NOT_BUILT_YET.lower()}")
        elif usage:
            st.caption("Tier caps · " + " · ".join(map(_cap_usage, usage)))
        with st.container(horizontal=True, vertical_alignment="center"):
            if problems is NOT_BUILT:
                st.markdown(f":gray[:material/construction: Legality: {state.NOT_BUILT_YET.lower()}]")
            elif problems:
                with st.popover(f"{len(problems)} to fix", icon=":material/warning:", type="tertiary"):
                    st.markdown(w.bullets(problems))
                st.space("stretch")
            else:
                st.markdown(f":green[:material/check_circle: Legal under {rules.name}]")
            st.button(
                "Save team",
                type="primary",
                key="builder_save",
                disabled=problems is not NOT_BUILT and bool(problems),
                on_click=_save,
            )
