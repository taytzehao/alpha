"""The recommender end to end on Season 1 data, with stand-in engines."""

import time

import pytest

from core.pokeleague.engine import BattleSummary, EngineError
from core.pokeleague.pool import load_pool
from core.pokeleague.recommender import RecommenderError, recommend, recommend_team
from core.pokeleague.rules import load_rules, parse_rules
from core.pokeleague.team import validate_team

S1 = load_rules("season1")


class FakeEngine:
    """Healthy, fast, and fond of teams that lead with a Dragon type's typical moves."""

    def __init__(self, healthy=True, fail_after=None):
        self._healthy = healthy
        self.fail_after = fail_after
        self.requests = 0

    def healthy(self):
        return self._healthy

    def battles(self, p1, opponents, seeds, ai="random", timeout=None):
        self.requests += 1
        if self.fail_after is not None and self.requests > self.fail_after:
            raise EngineError("engine fell over")
        strength = sum(len(s["moves"]) for s in p1) + len(p1[0]["species"]) % 3
        return [
            BattleSummary(i, seed, "p1" if (i + seed) % 30 < strength else "p2", 9, 0.4, 0.0)
            for i in range(len(opponents))
            for seed in seeds
        ]


def run(**kwargs):
    kwargs.setdefault("budget_s", 8)
    kwargs.setdefault("pool", load_pool())
    started = time.monotonic()
    result = recommend(S1, **kwargs)
    return result, time.monotonic() - started


def test_the_race_picks_a_legal_team_in_time():
    seen = []

    result, took = run(engine=FakeEngine(), on_improve=lambda team, source: seen.append(source))

    assert validate_team(result.team, S1) == []
    assert result.report.source == "race"
    assert result.report.battles > 0
    assert seen[:2] == ["greedy", "solver"] and "race" in seen
    assert took < 8 + 2


def test_with_the_engine_down_the_solvers_best_team_is_returned():
    result, _ = run(engine=FakeEngine(healthy=False))

    assert validate_team(result.team, S1) == []
    assert result.report.source == "solver"
    assert "engine" in result.report.note


def test_an_engine_that_fails_mid_race_still_leaves_a_legal_team():
    result, _ = run(engine=FakeEngine(fail_after=3))

    assert validate_team(result.team, S1) == []


def test_a_one_second_budget_still_returns_a_legal_team():
    result, took = run(engine=FakeEngine(), budget_s=1)

    assert validate_team(result.team, S1) == []
    assert took < 5


def test_the_lead_is_the_strongest_all_rounder():
    result, _ = run(engine=FakeEngine(healthy=False))

    assert result.team.members[0].pokemon == result.report.lead


def test_opponents_field_as_many_pokemon_as_the_season_allows():
    trio = parse_rules({"season": "T", "name": "Trio", "team_size": 3})

    class SizeRecorder(FakeEngine):
        sizes = set()

        def battles(self, p1, opponents, seeds, ai="random", timeout=None):
            self.sizes |= {len(o) for o in opponents}
            return super().battles(p1, opponents, seeds, ai, timeout)

    engine = SizeRecorder()
    recommend(trio, budget_s=5, engine=engine, pool=load_pool())

    assert engine.sizes == {3}


def test_rules_no_team_can_meet_are_explained():
    impossible = parse_rules({"season": "X", "name": "Nothing over 0", "tier_caps": [{"bst_over": 0, "max": 0}]})

    with pytest.raises(RecommenderError, match="tier caps"):
        recommend(impossible, engine=FakeEngine(healthy=False), budget_s=5, pool=load_pool())


def test_the_app_button_reuses_a_result_for_the_same_rules(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "core.pokeleague.recommender.recommend",
        lambda rules, **kw: calls.append(rules) or type("R", (), {"team": f"team for {rules.name}"})(),
    )
    recommend_team.cache_clear()

    first = recommend_team(S1)
    again = recommend_team(S1)

    assert first == again == "team for Season 1"
    assert len(calls) == 1
