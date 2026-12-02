"""League screen: switch league, read its rules, manage its teams, start and review battles."""

from __future__ import annotations

import json
from dataclasses import asdict

import streamlit as st

from core.pokeleague.battle import simulate_battle
from core.pokeleague.league import DEFAULT_SEASON, League, delete_team, record_battle
from core.pokeleague.team import Team, TeamError, export_filename, export_team, validate_team
from ui.components import battle_view, league_data
from ui.components import league_state as state
from ui.components import league_widgets as w
from ui.components.league_data import NOT_BUILT
from ui.components.league_form import open_new_league
from ui.components.team_builder import open_builder


def render() -> None:
    league = state.current()
    _app_bar()
    _league_switcher()
    _league_head(league)
    if _section(league) == state.BATTLES:
        _battles(league)
    else:
        _teams(league)


def _app_bar() -> None:
    with st.container(horizontal=True, vertical_alignment="center", key="pl-brand"):
        st.title("PokéLeague", anchor=False, width="content")
        if state.is_sample():
            st.badge("Sample data", icon=":material/science:", color="orange")
    if state.is_sample():
        st.caption("Sample data: league storage isn't built yet, so this is a fixed Season 1 league and nothing you change is saved.")


def _league_switcher() -> None:
    ss = st.session_state
    labels = {season: f"{league.rules.name} · {season}" for season, league in state.leagues().items()}
    ss.league_picker = ss.pl_league
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.pills(
            "League",
            list(labels),
            format_func=labels.__getitem__,
            key="league_picker",
            label_visibility="collapsed",
            on_change=lambda: ss.league_picker and state.select_league(ss.league_picker),
        )
        st.button("New league", icon=":material/add:", key="new_league", on_click=open_new_league)


def _league_head(league: League) -> None:
    rules = league.rules
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.header(rules.name, anchor=False, width="content")
        st.badge(rules.season, color="gray")
        if rules.season == DEFAULT_SEASON:
            st.badge("Default", color="yellow")
    st.markdown(" ".join(f":gray-badge[{line}]" for line in w.rule_lines(rules)))
    with st.expander("View rules JSON", icon=":material/code:"):
        st.caption(f"Leagues are configuration, not code. This is the whole ruleset behind {rules.name}.")
        st.code(json.dumps(asdict(rules), indent=2), language="json")


def _section(league: League) -> str:
    ss = st.session_state
    counts = {state.TEAMS: len(league.teams), state.BATTLES: len(league.battles)}
    ss.league_section = ss.pl_section
    st.segmented_control(
        "Section",
        list(counts),
        format_func=lambda section: f"{section} · {counts[section]}",
        key="league_section",
        required=True,
        label_visibility="collapsed",
        width="stretch",
        on_change=lambda: ss.update(pl_section=ss.league_section, pl_confirm_delete=None),
    )
    return ss.pl_section


# --- Teams --------------------------------------------------------------------------------


def _teams(league: League) -> None:
    ss = st.session_state
    st.button("Build a team", icon=":material/add:", key="build_team", width="stretch", on_click=open_builder)
    if not league.teams:
        st.info(
            f"No teams in {league.rules.name} yet. Build one slot by slot, or open the builder "
            "and let the AI pick the strongest legal team."
        )
        return
    picked = [name for name in ss.pl_picked if any(t.name == name for t in league.teams)]
    for team in league.teams:
        _team_card(league, team, full=len(picked) >= 2 and team.name not in picked)
    if len(league.teams) >= 2:
        _autobattle_bar(picked)


def _team_card(league: League, team: Team, full: bool) -> None:
    ss = st.session_state
    season = league.rules.season
    pick_key = f"pick:{season}:{team.name}"
    ss[pick_key] = team.name in ss.pl_picked

    with st.container(border=True, gap="small"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.checkbox(team.name, key=pick_key, disabled=full, on_change=_toggle_pick, args=(pick_key, team.name))
            st.space("stretch")
            problems = _legality_badge(team, league)
        with st.container(horizontal=True, gap="small"):
            for slot, member in enumerate(team.members, start=1):
                lead = " :gray-badge[Lead]" if slot == 1 else ""
                st.markdown(f":gray[{slot}] {w.display_name(member.pokemon)}{lead}", width=140)
        if problems:
            st.caption(f":red[{problems[0]}]")
        with st.expander("Abilities and moves"):
            st.markdown(
                "\n".join(
                    f"- **{w.display_name(m.pokemon)}** · {w.display_name(m.ability)}  \n"
                    f"  :gray[{', '.join(map(w.display_name, m.moves))}]"
                    for m in team.members
                )
            )
        _team_actions(league, team)


def _legality_badge(team: Team, league: League) -> list[str]:
    problems = league_data.check(validate_team, team, league.rules)
    if problems is NOT_BUILT:
        st.badge("Not checked", icon=":material/construction:", color="gray", help="Not built yet: team validation.")
        return []
    if problems:
        st.badge("Not legal", icon=":material/close:", color="red")
    else:
        st.badge("Legal", icon=":material/check:", color="green")
    return problems


def _team_actions(league: League, team: Team) -> None:
    ss = st.session_state
    season = league.rules.season
    if ss.get("pl_confirm_delete") == team.name:
        st.caption(f"Delete **{team.name}**? Its past battles stay.")
        with st.container(horizontal=True):
            st.button("Keep", key=f"keep:{season}:{team.name}", on_click=lambda: ss.update(pl_confirm_delete=None))
            st.button(
                "Delete",
                icon=":material/delete:",
                type="primary",
                key=f"confirm_delete:{season}:{team.name}",
                on_click=_delete,
                args=(season, team.name),
            )
        return

    with st.container(horizontal=True, horizontal_alignment="distribute"):
        st.button(
            "Edit", icon=":material/edit:", type="tertiary", key=f"edit:{season}:{team.name}",
            on_click=open_builder, args=(team,),
        )
        st.button(
            "Export", icon=":material/download:", type="tertiary", key=f"export:{season}:{team.name}",
            on_click=_export, args=(league, team),
        )
        st.button(
            "Delete", icon=":material/delete:", type="tertiary", key=f"delete:{season}:{team.name}",
            on_click=lambda: ss.update(pl_confirm_delete=team.name),
        )
    export = ss.get("pl_export")
    if export and export["team"] == team.name:
        st.code(export["json"], language="json")
        st.download_button(
            f"Download {export['filename']}",
            export["json"],
            file_name=export["filename"],
            mime="application/json",
            icon=":material/download:",
            type="primary",
            width="stretch",
            on_click="ignore",
            key=f"download:{season}:{team.name}",
        )


def _toggle_pick(key: str, name: str) -> None:
    ss = st.session_state
    others = [n for n in ss.pl_picked if n != name]
    ss.pl_picked = (others + [name])[-2:] if ss[key] else others
    ss.pl_confirm_delete = None


def _export(league: League, team: Team) -> None:
    with state.stub_guard("exporting teams"):
        try:
            payload = export_team(team, league.rules)
        except TeamError as error:
            state.notify(f"Can't export {team.name} yet: " + " ".join(error.errors), icon=":material/error:")
            return
        st.session_state.pl_export = {
            "team": team.name,
            "filename": export_filename(league.rules),
            "json": json.dumps(payload, indent=2),
        }


def _delete(season: str, name: str) -> None:
    ss = st.session_state
    ss.pl_confirm_delete = None
    with state.stub_guard("deleting teams"):
        delete_team(season, name)
        state.reload()
        ss.pl_picked = [n for n in ss.pl_picked if n != name]
        state.notify(f"Deleted {name}. Its past battles stay in history.")


def _autobattle_bar(picked: list[str]) -> None:
    with w.action_bar(), st.container(horizontal=True, vertical_alignment="center"):
        if len(picked) == 2:
            st.markdown(f":blue[**{picked[0]}**] vs :red[**{picked[1]}**]")
        else:
            st.caption(f"Tick two teams to battle · {len(picked)} of 2")
        st.button(
            "Autobattle",
            icon=":material/swords:",
            type="primary",
            key="autobattle",
            disabled=len(picked) != 2,
            on_click=_autobattle,
        )


def _autobattle() -> None:
    ss = st.session_state
    league = state.current()
    team_a, team_b = (next(t for t in league.teams if t.name == name) for name in ss.pl_picked)
    try:
        battle = simulate_battle(team_a, team_b, league.rules)
        index = record_battle(league.rules.season, battle)
        state.reload()
        sample = False
    except NotImplementedError:
        if not league.battles:
            state.not_built("autobattle")
            return
        state.not_built("autobattle. Replaying the sample battle instead")
        index, sample = len(league.battles) - 1, True
    ss.pl_picked = []
    battle_view.open_live(index, sample=sample)


# --- Battles -------------------------------------------------------------------------------


def _battles(league: League) -> None:
    if not league.battles:
        st.info(
            "No battles yet. Tick two teams under Teams and press Autobattle. "
            "Every battle is 10 fights, and its report lands here."
        )
        return
    for index in reversed(range(len(league.battles))):
        battle = league.battles[index]
        names = w.team_names(battle)
        wins = {side: sum(f.winner == side for f in battle.fights) for side in ("a", "b")}
        result = f"{names[battle.winner]} won" if battle.winner else "Draw"
        when = battle.played_at.strftime("%-d %b, %H:%M") if battle.played_at else "Sample"
        with st.container(border=True, gap="small"):
            st.markdown(
                f":gray[#{index + 1}] :blue[**{names['a']}**] **{wins['a']}–{wins['b']}** :red[**{names['b']}**]"
            )
            st.caption(f"{w.mini_strip(battle)}  {result} · {when}")
            with st.container(horizontal=True, horizontal_alignment="right"):
                st.button(
                    "Report",
                    icon=":material/chevron_right:",
                    icon_position="right",
                    type="tertiary",
                    key=f"open_battle:{index}",
                    on_click=battle_view.open_report,
                    args=(index,),
                )
