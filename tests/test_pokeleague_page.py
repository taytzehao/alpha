"""Click-through of the PokéLeague page, driven by Streamlit's AppTest.

Rules, the catalog and team legality are real. League storage, battles and the
recommender are still stubs, so the page shows sample leagues and answers those
actions with a "Not built yet" toast.
"""

import socket
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "ui" / "pages" / "pokeleague.py"
SAMPLE_TEAMS = ["Heavy hitters", "Speedsters", "Fan favourites"]


def open_page() -> AppTest:
    at = AppTest.from_file(str(PAGE), default_timeout=10).run()
    assert not at.exception
    return at


def run(at: AppTest) -> AppTest:
    at.run()
    assert not at.exception
    return at


def click(at: AppTest, key: str) -> AppTest:
    at.button(key=key).click()
    return run(at)


def pick(at: AppTest, *teams: str) -> AppTest:
    for team in teams:
        at.checkbox(key=f"pick:S1:{team}").check()
    return run(at)


def show_battles(at: AppTest) -> AppTest:
    at.segmented_control(key="league_section").set_value("Battles")
    return run(at)


def headings(at: AppTest) -> list[str]:
    return [h.value for h in (*at.title, *at.header, *at.subheader)]


def text(at: AppTest) -> str:
    parts = [e.value for e in (*at.markdown, *at.caption, *at.info, *at.success, *at.error)]
    return "\n".join(parts)


def team_names(at: AppTest) -> list[str]:
    return [c.label for c in at.checkbox if c.key and c.key.startswith("pick:")]


def toasts(at: AppTest) -> list[str]:
    return [t.value for t in at.toast]


# --- League screen ---------------------------------------------------------------


def test_opens_on_the_season_1_league():
    at = open_page()

    assert at.title[0].value == "PokéLeague"
    assert at.pills(key="league_picker").value == "S1"
    assert "Season 1" in headings(at)
    assert at.segmented_control(key="league_section").value == "Teams"
    assert team_names(at) == SAMPLE_TEAMS


def test_says_it_is_showing_sample_data():
    at = open_page()

    assert "Sample data" in text(at)


# --- New league -------------------------------------------------------------------


def test_new_league_opens_and_back_returns_to_the_league():
    at = click(open_page(), "new_league")

    assert "New league" in headings(at)
    assert at.text_input(key="nl_name").value == ""
    assert at.text_input(key="nl_season").value == "S2"

    at = click(at, "nl_back")

    assert at.pills(key="league_picker").value == "S1"
    assert team_names(at) == SAMPLE_TEAMS


def test_new_league_form_starts_from_season_1_rules():
    at = click(open_page(), "new_league")

    assert at.number_input(key="nl_team_size").value == 6
    assert at.number_input(key="nl_max_moves").value == 4
    assert at.pills(key="nl_categories").value == [
        "legendary",
        "mythical",
        "paradox",
        "ultra-beast",
    ]
    caps = [(at.number_input(key=f"cap_{i}_max").value, at.number_input(key=f"cap_{i}_bst").value) for i in range(3)]
    assert caps == [(1, 550), (2, 500), (4, 450)]


def test_creating_a_league_lists_what_to_fix():
    at = click(click(open_page(), "new_league"), "nl_create")

    assert "Name is required." in text(at)
    assert toasts(at) == []


def test_a_checked_league_reaches_storage_which_is_not_built_yet():
    at = click(open_page(), "new_league")
    at.text_input(key="nl_name").input("Season 2")
    at = click(at, "nl_create")

    assert toasts(at) == ["Not built yet: creating leagues."]


# --- Team builder -----------------------------------------------------------------


def test_build_a_team_opens_an_empty_builder_with_a_slot_per_member():
    at = click(open_page(), "build_team")

    assert "Build a team" in headings(at)
    assert at.text_input(key="builder_name").value == ""
    pokemon = [s for s in at.selectbox if s.key and s.key.endswith("_pokemon")]
    assert [s.key for s in pokemon] == [f"slot_{i}_pokemon" for i in range(6)]
    assert all(s.value is None for s in pokemon)
    assert at.button(key="builder_ai")
    assert at.button(key="builder_save")


def test_edit_loads_the_team_into_the_builder():
    at = click(open_page(), "edit:S1:Speedsters")

    assert "Edit Speedsters" in headings(at)
    assert at.text_input(key="builder_name").value == "Speedsters"
    assert at.selectbox(key="slot_0_pokemon").value == "weavile"
    assert at.selectbox(key="slot_0_ability").value == "pressure"
    assert at.multiselect(key="slot_0_moves").value == ["knock-off", "ice-punch", "low-kick", "ice-shard"]


def test_an_empty_team_cannot_be_saved():
    at = click(open_page(), "build_team")

    assert at.button(key="builder_save").disabled
    assert "Add 6 more Pokémon: a team has 6." in text(at)


def test_a_legal_team_reaches_storage_which_is_not_built_yet():
    at = click(click(open_page(), "edit:S1:Heavy hitters"), "builder_save")

    assert toasts(at) == ["Not built yet: saving teams."]


def test_the_ai_button_fills_every_slot_with_a_legal_team(monkeypatch):
    from core.pokeleague.recommender import recommend_team

    with socket.socket() as sock:  # no engine: the solver's team stands
        sock.bind(("127.0.0.1", 0))
        monkeypatch.setenv("ENGINE_URL", f"http://127.0.0.1:{sock.getsockname()[1]}")
    monkeypatch.setenv("POKELEAGUE_AI_BUDGET", "5")
    recommend_team.cache_clear()
    at = click(open_page(), "build_team")

    at.button(key="builder_ai").click()
    at = at.run(timeout=60)

    assert not at.exception
    assert all(at.selectbox(key=f"slot_{i}_pokemon").value for i in range(6))
    assert at.text_input(key="builder_name").value == "AI team"
    assert "Legal under Season 1" in text(at)
    assert not at.button(key="builder_save").disabled


def test_builder_back_returns_to_the_league():
    at = click(click(open_page(), "build_team"), "builder_back")

    assert team_names(at) == SAMPLE_TEAMS


# --- Autobattle --------------------------------------------------------------------


def test_autobattle_is_enabled_only_when_two_teams_are_ticked():
    at = open_page()
    assert at.button(key="autobattle").disabled

    at = pick(at, "Heavy hitters")
    assert at.button(key="autobattle").disabled

    at = pick(at, "Speedsters")
    assert not at.button(key="autobattle").disabled
    assert at.checkbox(key="pick:S1:Fan favourites").disabled


def test_autobattle_opens_the_live_battle_and_exit_returns_to_the_league():
    at = click(pick(open_page(), "Heavy hitters", "Speedsters"), "autobattle")

    assert "Autobattle" in headings(at)
    assert "Fight 1 of 10" in text(at)

    at = click(at, "exit_battle")

    assert at.pills(key="league_picker").value == "S1"
    assert team_names(at) == SAMPLE_TEAMS


def test_autobattle_replays_the_sample_battle_while_the_simulator_is_a_stub():
    at = click(pick(open_page(), "Heavy hitters", "Speedsters"), "autobattle")

    assert toasts(at) == ["Not built yet: autobattle. Replaying the sample battle instead."]


def test_skipping_the_live_battle_shows_the_result_and_links_to_the_report():
    at = click(pick(open_page(), "Heavy hitters", "Speedsters"), "autobattle")
    at = click(at, "skip_battle")

    assert "Heavy hitters won the battle 6–4." in text(at)

    at = click(at, "battle_report")

    assert "Battle #1" in headings(at)


# --- Battle report -------------------------------------------------------------------


def test_a_report_opens_from_battles():
    at = click(show_battles(open_page()), "open_battle:0")

    assert "Battle #1" in headings(at)
    assert "Heavy hitters won the battle 6–4." in text(at)
    assert len(at.table) == 1
    fights = [e.label for e in at.expander if e.label.startswith("Fight ")]
    assert len(fights) == 10
    assert "Turn 1" in text(at)


def test_report_back_returns_to_the_battles_list():
    at = click(click(show_battles(open_page()), "open_battle:0"), "report_back")

    assert at.segmented_control(key="league_section").value == "Battles"
    assert at.button(key="open_battle:0")


# --- Export -------------------------------------------------------------------------------


def test_exporting_a_legal_team_shows_its_submission_file():
    at = click(open_page(), "export:S1:Heavy hitters")

    exported = [c.value for c in at.code if '"team": [' in c.value]
    assert toasts(at) == []
    assert len(exported) == 1
    assert '"season": "S1"' in exported[0]
    assert '"pokemon": "garchomp"' in exported[0]


def test_an_illegal_team_says_why_it_cannot_be_exported():
    at = click(open_page(), "export:S1:Speedsters")

    assert toasts(at) == [
        "Can't export Speedsters yet: At most 2 Pokémon over BST 500: this team has 5 "
        "(Weavile, Greninja, Jolteon, Infernape, Excadrill). At most 4 Pokémon over BST 450: "
        "this team has 5 (Weavile, Greninja, Jolteon, Infernape, Excadrill)."
    ]


# --- Stubbed actions --------------------------------------------------------------------

STUBBED_ACTIONS = {
    "deleting teams": ["delete:S1:Speedsters", "confirm_delete:S1:Speedsters"],
}


@pytest.mark.parametrize("feature, clicks", STUBBED_ACTIONS.items(), ids=list(STUBBED_ACTIONS))
def test_a_stubbed_action_says_it_is_not_built_yet(feature, clicks):
    at = open_page()
    for key in clicks:
        assert toasts(at) == []
        at = click(at, key)

    assert toasts(at) == [f"Not built yet: {feature}."]
