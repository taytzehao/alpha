"""The "AI: build the strongest team" button, and the command-line builder behind season1-team.json.

Hard constraint from the brief: for an unseen ruleset it must return a legal
team within 2 minutes on 2 vCPU / 4 GB. So every phase runs against one shared
``Deadline``, and a legal team is in hand from the first second:

1. **Sets and matchup table:** one set per allowed Pokémon, scored 1-v-1
   against the practice pool's members (``search.build_problem``).
2. **Greedy team:** instant and legal; the first incumbent.
3. **Shortlist:** CP-SAT finds up to 16 strong, different teams; its best is
   the next incumbent.
4. **Race:** the battle engine plays the shortlist against the practice pool by
   successive halving (``race``); the winner is the next incumbent.
5. **Polish:** a short race between the winner's possible leads.

If the engine is down or fails, the latest incumbent stands. Each incumbent is
passed to ``on_improve``, so the command-line builder can keep a legal file on
disk the whole time.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

from core.pokeleague.deadline import Deadline
from core.pokeleague.rules import LeagueRules
from core.pokeleague.search import RecommenderError, Problem, build_problem, greedy_team, shortlist
from core.pokeleague.team import Team, validate_team

__all__ = ["Recommendation", "RecommendationReport", "RecommenderError", "recommend", "recommend_team"]

SHORTLIST_SIZE = 16
SHORTLIST_SHARE = 0.1
"""Share of the budget the solver may use (at most ``SHORTLIST_MAX_S``)."""
SHORTLIST_MAX_S = 10.0
POLISH_SHARE = 0.1
"""Share of the budget kept back from the race for choosing the lead."""
FINAL_RESERVE_S = 1.0
"""Time kept back at the very end for checking and writing the team."""
FIRST_RATE_GUESS = 100.0
"""Battles per second assumed until the race measures the real rate."""
DEFAULT_APP_BUDGET_S = 30.0


@dataclass
class RecommendationReport:
    source: str = "greedy"
    """Which phase produced the team: greedy, solver or race."""
    note: str = ""
    lead: str = ""
    candidates: int = 0
    shortlisted: int = 0
    battles: int = 0
    rounds: int = 0
    rate: float = 0.0
    win_rate: float | None = None
    """In the race, against the practice pool's training teams (biased up by selection)."""
    margin: float | None = None
    by_ai: dict[str, float] = field(default_factory=dict)
    phases: dict[str, float] = field(default_factory=dict)
    """Phase -> seconds from the start when it ended."""


@dataclass
class Recommendation:
    team: Team
    report: RecommendationReport


def _team(problem: Problem, picks: list[int], name: str) -> Team:
    """Members strongest all-rounder first, so slot 1 leads with it."""
    solo = problem.solo
    ordered = sorted(picks, key=lambda i: -solo[i])
    return Team(name, tuple(problem.candidates[i] for i in ordered))


def _leads(team: Team) -> list[Team]:
    """The team once per member, with that member in slot 1."""
    members = team.members
    return [Team(team.name, (m, *members[:i], *members[i + 1 :])) for i, m in enumerate(members)]


def _healthy(engine) -> bool:
    try:
        return bool(engine.healthy())
    except Exception:  # noqa: BLE001 - any failure means "don't race"
        return False


def recommend(
    rules: LeagueRules,
    *,
    name: str = "AI team",
    budget_s: float = 100.0,
    engine=None,
    pool=None,
    on_improve: Callable[[Team, str], None] | None = None,
) -> Recommendation:
    """The strongest legal team the recommender can find under ``rules`` within ``budget_s`` seconds.

    Raises ``RecommenderError``, worded for the player, if no legal team exists.
    """
    from core.pokeleague.engine import BattleEngine
    from core.pokeleague.pool import load_pool
    from core.pokeleague.race import race

    deadline = Deadline(budget_s)
    report = RecommendationReport()
    pool = (pool or load_pool()).sized(rules.team_size)
    engine = engine or BattleEngine.from_env()

    def improve(team: Team, source: str) -> Team:
        report.source = source
        report.lead = team.members[0].pokemon
        if on_improve:
            on_improve(team, source)
        return team

    problem = build_problem(rules, pool.threats())
    report.candidates = len(problem.candidates)
    report.phases["sets"] = deadline.elapsed()

    greedy_picks = greedy_team(problem)
    greedy = improve(_team(problem, greedy_picks, name), "greedy")
    best = greedy
    report.phases["greedy"] = deadline.elapsed()

    solver_time = min(SHORTLIST_MAX_S, SHORTLIST_SHARE * budget_s, deadline.remaining() - FINAL_RESERVE_S)
    picks = shortlist(problem, k=SHORTLIST_SIZE, time_limit=solver_time, hint=greedy_picks) if solver_time > 0 else []
    shortlisted = [_team(problem, p, name) for p in picks]
    report.shortlisted = len(shortlisted)
    if shortlisted:
        best = improve(shortlisted[0], "solver")
    report.phases["shortlist"] = deadline.elapsed()

    if not _healthy(engine):
        report.note = "The battle engine is unreachable, so the solver's best team stands without a race."
    elif shortlisted:
        polish = POLISH_SHARE * budget_s
        result = race(shortlisted, pool.train, engine, rules, deadline, rate=FIRST_RATE_GUESS, until=polish)
        report.battles, report.rounds, report.rate = result.battles, result.rounds, result.rate
        winner = result.standings[0] if result.battles else None
        if winner and winner.battles:
            best = improve(winner.team, "race")
            report.win_rate, report.margin = winner.win_rate, winner.mean_margin
            report.by_ai = {ai: w / n for ai, (w, n) in winner.by_ai.items() if n}
        report.phases["race"] = deadline.elapsed()

        if winner and deadline.remaining() > FINAL_RESERVE_S + 1:
            leads = race(_leads(best), pool.train, engine, rules, deadline, rate=result.rate, until=FINAL_RESERVE_S, seed=1)
            report.battles += leads.battles
            if leads.battles and leads.standings[0].battles:
                best = improve(leads.standings[0].team, "race")
            report.phases["lead"] = deadline.elapsed()

    if validate_team(best, rules):  # never expected; the greedy team is always legal
        best = improve(greedy, "greedy")
    report.phases["done"] = deadline.elapsed()
    return Recommendation(best, report)


@lru_cache(maxsize=8)
def recommend_team(rules: LeagueRules, name: str = "AI team", budget_s: float | None = None) -> Team:
    """``recommend`` for the app's button: a shorter budget, and remembered per ruleset.

    The budget comes from ``POKELEAGUE_AI_BUDGET`` (seconds, default 30).
    """
    budget = budget_s or float(os.environ.get("POKELEAGUE_AI_BUDGET", DEFAULT_APP_BUDGET_S))
    return recommend(rules, name=name, budget_s=budget).team
