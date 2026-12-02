"""Display pieces shared by the PokéLeague screens: app bar, bottom action bar, battle bits."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from core.pokeleague.battle import Battle, Fight, Turn
from core.pokeleague.rules import LeagueRules

SIDE_COLOR = {"a": "blue", "b": "red"}
SIDE_DOT = {"a": "🔵", "b": "🔴"}
TYPE_COLOR = {
    "fire": "orange", "water": "blue", "grass": "green", "electric": "yellow", "ice": "blue",
    "fighting": "red", "poison": "violet", "ground": "orange", "flying": "blue", "psychic": "violet",
    "bug": "green", "rock": "orange", "ghost": "violet", "dragon": "violet", "dark": "gray",
    "steel": "gray", "fairy": "red", "normal": "gray",
}


def display_name(slug: str) -> str:
    """``"great-tusk"`` → ``"Great Tusk"``, ``"u-turn"`` → ``"U-Turn"``."""
    parts = slug.split("-")
    if len(parts) > 1 and len(parts[0]) == 1:
        return "-".join(p.capitalize() for p in parts)
    return " ".join(p.capitalize() for p in parts)


def bullets(lines: Iterable[str]) -> str:
    return "\n".join(f"- {line}" for line in lines)


def app_bar(
    title: str,
    subtitle: str,
    *,
    back_label: str,
    back_key: str,
    on_back: Callable[..., Any],
    args: tuple = (),
    kwargs: dict[str, Any] | None = None,
    back_icon: str = ":material/arrow_back:",
) -> None:
    """Top of a pushed screen: a back (or exit) button, then the screen's title."""
    st.button(back_label, icon=back_icon, type="tertiary", key=back_key, on_click=on_back, args=args, kwargs=kwargs)
    st.subheader(title, anchor=False)
    st.caption(subtitle)


def action_bar() -> DeltaGenerator:
    """Bottom bar for a screen's primary actions. ``pokeleague.css`` pins it to the bottom."""
    return st.container(key="pl-actionbar", gap="small")


def rule_lines(rules: LeagueRules) -> list[str]:
    """A league's rules as short phrases, for chips and summaries."""
    lines = [f"{rules.team_size} Pokémon", f"Up to {rules.max_moves} moves"]
    if rules.banned_categories:
        lines.append("No " + " · ".join(rules.banned_categories))
    if rules.banned_pokemon:
        lines.append("Banned: " + ", ".join(map(display_name, rules.banned_pokemon)))
    if rules.banned_moves:
        lines.append("Banned moves: " + ", ".join(map(display_name, rules.banned_moves)))
    lines += [f"BST over {cap.bst_over}: max {cap.max}" for cap in rules.tier_caps]
    return lines


def type_badges(types: Iterable[str]) -> str:
    return " ".join(f":{TYPE_COLOR.get(t, 'gray')}-badge[{t}]" for t in types)


# --- Battles ---------------------------------------------------------------------------


def team_names(battle: Battle) -> dict[str, str]:
    return {"a": battle.team_a.name, "b": battle.team_b.name}


def scoreboard(battle: Battle, fights: Iterable[Fight]) -> None:
    """Both teams and the fights each has won so far."""
    fights = list(fights)
    names = team_names(battle)
    wins = {side: sum(f.winner == side for f in fights) for side in ("a", "b")}
    with st.container(border=True, horizontal=True, vertical_alignment="center", key=None):
        st.markdown(f":blue[**{names['a']}**]", width="stretch")
        with st.container(width="content", gap=None, horizontal_alignment="center"):
            st.markdown(f"### {wins['a']}–{wins['b']}", anchors=False, text_alignment="center")
            st.caption("Fights won", text_alignment="center")
        st.markdown(f":red[**{names['b']}**]", width="stretch", text_alignment="right")


def fight_strip(battle: Battle, finished: int, live: bool = False) -> str:
    """One numbered badge per fight: the winner's colour, then the fight in progress, then grey."""
    marks = []
    for index, fight in enumerate(battle.fights):
        if index < finished:
            marks.append(f":{SIDE_COLOR[fight.winner]}-badge[{fight.number}]")
        elif live and index == finished:
            marks.append(f":orange-badge[:material/swords: {fight.number}]")
        else:
            marks.append(f":gray-badge[{fight.number}]")
    return " ".join(marks)


def mini_strip(battle: Battle) -> str:
    return "".join("🟦" if f.winner == "a" else "🟥" for f in battle.fights)


def battle_log(turns: Iterable[Turn]) -> None:
    """Turn-by-turn actions, with a ⋯ wherever turns were left out."""
    previous = None
    for turn in turns:
        if previous is not None and turn.number > previous + 1:
            st.caption("⋯")
        lines = [f":{SIDE_COLOR[e.side]}[●] {e.text}" for e in turn.events]
        st.markdown(f":gray[**Turn {turn.number}**]  \n" + "  \n".join(lines))
        previous = turn.number
