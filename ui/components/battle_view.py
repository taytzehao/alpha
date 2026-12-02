"""Battle screens: the live replay after Autobattle, and the full report from Battles.

A battle is simulated in full before it is shown (see ``core.pokeleague.battle``),
so the live screen only replays saved turns and Exit loses nothing.
"""

from __future__ import annotations

import streamlit as st

from core.pokeleague.battle import Battle, Fight, SideState, Turn
from ui.components import league_data
from ui.components import league_state as state
from ui.components import league_widgets as w

TICK_SECONDS = 0.5
SPEEDS = {"1×": 1, "3×": 3, "10×": 10}


def open_live(index: int, sample: bool = False) -> None:
    """Callback: replay battle ``index`` of the current league."""
    state.go(
        state.BATTLE,
        pl_live=index,
        pl_live_frame=0,
        pl_live_speed="1×",
        pl_live_paused=False,
        pl_live_sample=sample,
    )


def open_report(index: int) -> None:
    """Callback: show the full report for battle ``index`` of the current league."""
    state.go(state.REPORT, pl_report=index)


def _when(battle: Battle) -> str:
    return battle.played_at.strftime("%-d %b, %H:%M") if battle.played_at else "Sample"


# --- Live replay --------------------------------------------------------------------


def render_live() -> None:
    ss = st.session_state
    league = state.current()
    index = ss.pl_live
    battle = league.battles[index]
    frames = [(fight, turn) for fight in battle.fights for turn in fight.turns]

    w.app_bar(
        "Autobattle",
        f"{league.rules.name} · {len(battle.fights)} fights",
        back_label="Exit",
        back_key="exit_battle",
        on_back=_exit,
        back_icon=":material/close:",
    )
    if ss.pl_live_sample:
        st.caption(":material/science: Sample battle. Autobattle isn't built yet, so this replays the league's sample battle.")

    if ss.pl_live_frame >= len(frames):
        _finished(battle, index)
        return
    _ticker(battle, frames)
    _controls(len(frames))


def _ticker(battle: Battle, frames: list[tuple[Fight, Turn]]) -> None:
    """Draw one frame, then advance. Only this fragment reruns on each tick; buttons
    that change the screen sit outside it, because a click inside a fragment only
    reruns the fragment."""
    ss = st.session_state
    paused = ss.pl_live_paused

    @st.fragment(run_every=None if paused else TICK_SECONDS)
    def ticker() -> None:
        frame = ss.pl_live_frame
        if frame >= len(frames):
            st.rerun()  # redraw the whole screen as finished, and stop ticking
        fight, turn = frames[frame]
        _draw_frame(battle, fight, turn)
        if not paused:
            ss.pl_live_frame = frame + SPEEDS[ss.pl_live_speed]

    ticker()


def _draw_frame(battle: Battle, fight: Fight, turn: Turn) -> None:
    played = battle.fights[: fight.number - 1]
    w.scoreboard(battle, played)
    st.markdown(w.fight_strip(battle, len(played), live=True))
    with st.container(horizontal=True, horizontal_alignment="distribute"):
        st.markdown(f"**Fight {fight.number} of {len(battle.fights)}**", width="content")
        st.markdown(f":gray[Turn {turn.number}]", width="content")
    with st.container(horizontal=True, gap="small"):
        _fighter(battle, "a", turn.a)
        _fighter(battle, "b", turn.b)
    with st.container(height=240, border=True, autoscroll=True):
        w.battle_log(t for t in fight.turns if t.number <= turn.number)


def _fighter(battle: Battle, side: str, now: SideState) -> None:
    team = battle.team_a if side == "a" else battle.team_b
    info = league_data.pokemon_info(now.active)
    with st.container(border=True, gap="small"):
        st.caption(f":{w.SIDE_COLOR[side]}[● **{team.name}**]")
        st.markdown(f"**{w.display_name(now.active)}**" if now.active else ":gray[No Pokémon left]")
        if info:
            st.markdown(w.type_badges(info.types))
        st.progress(now.hp / 100, text=f"{now.hp}% HP")
        st.caption("●" * now.left + "○" * (len(team.members) - now.left))


def _controls(total_frames: int) -> None:
    ss = st.session_state
    ss.battle_speed = ss.pl_live_speed
    paused = ss.pl_live_paused
    with w.action_bar(), st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.segmented_control(
            "Replay speed",
            list(SPEEDS),
            key="battle_speed",
            required=True,
            label_visibility="collapsed",
            on_change=lambda: ss.update(pl_live_speed=ss.battle_speed),
        )
        st.button(
            "",
            icon=":material/play_arrow:" if paused else ":material/pause:",
            help="Resume" if paused else "Pause",
            key="battle_pause",
            on_click=lambda: ss.update(pl_live_paused=not paused),
        )
        st.button(
            "Skip",
            icon=":material/skip_next:",
            key="skip_battle",
            on_click=lambda: ss.update(pl_live_frame=total_frames),
        )


def _finished(battle: Battle, index: int) -> None:
    w.scoreboard(battle, battle.fights)
    st.markdown(w.fight_strip(battle, len(battle.fights)))
    verdict, *reasons = battle.summary
    if battle.winner:
        st.success(f"**{verdict}**", icon=":material/trophy:")
    else:
        st.info(f"**{verdict}**")
    st.markdown(w.bullets(reasons))
    with w.action_bar(), st.container(horizontal=True):
        st.button("Back to teams", key="battle_back", on_click=_exit)
        st.button(
            "See full report",
            type="primary",
            key="battle_report",
            width="stretch",
            on_click=open_report,
            args=(index,),
        )


def _exit() -> None:
    if not st.session_state.pl_live_sample:
        state.notify("Battle saved. Its report is under Battles.")
    state.go(state.LEAGUE, pl_section=state.TEAMS)


# --- Report --------------------------------------------------------------------------


def render_report() -> None:
    league = state.current()
    index = st.session_state.pl_report
    battle = league.battles[index]
    names = w.team_names(battle)
    n = len(battle.fights)

    w.app_bar(
        f"Battle #{index + 1}",
        f"{league.rules.name} · {_when(battle)}",
        back_label="Back to battles",
        back_key="report_back",
        on_back=state.go,
        args=(state.LEAGUE,),
        kwargs={"pl_section": state.BATTLES},
    )
    w.scoreboard(battle, battle.fights)
    st.markdown(w.fight_strip(battle, n))

    with st.container(border=True):
        st.markdown("**Overall summary**")
        st.markdown(w.bullets(battle.summary))

    with st.container(border=True):
        st.markdown(f"**Pokémon across all {n} fights**")
        st.table(
            [
                {
                    "Pokémon": f"{w.SIDE_DOT[t.side]} {w.display_name(t.pokemon)}",
                    "KOs": t.kos,
                    "Fainted": f"{t.faints}/{n}",
                    "Dmg/fight": f"{t.damage_per_fight:.0f}%",
                }
                for t in battle.totals
            ],
            hide_index=True,
        )
        st.caption(f"{w.SIDE_DOT['a']} {names['a']} · {w.SIDE_DOT['b']} {names['b']}")

    st.markdown("**Fights**")
    for fight in battle.fights:
        last = fight.turns[-1] if fight.turns else None
        left = last.side(fight.winner).left if last else 0
        turns = last.number if last else 0
        label = (
            f"Fight {fight.number} · {w.SIDE_DOT[fight.winner]} {names[fight.winner]} won · "
            f"{left} left · {turns} turns"
        )
        with st.expander(label):
            st.markdown("**Summary**")
            st.markdown(w.bullets(fight.summary))
            st.markdown("**Actions**")
            with st.container(height=300, border=True):
                w.battle_log(fight.turns)
