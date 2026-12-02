"""Choose teams from the matchup table, under the league's rules.

The score a team gets:

- **Coverage:** for each threat, how many members counter it (win chance at
  least ``COUNTER``), counting at most ``MAX_COUNTED``, times the threat's
  weight. Two answers to a threat beat one, because the first may already have
  fainted; a third adds nothing.
- **Strength:** plus ``SOLO_WEIGHT`` times the members' average win chance
  against the whole pool, so all-round strong Pokémon break ties.

``greedy_team`` adds the member that raises the score most, while the tier caps
allow it: instant, and always legal. ``shortlist`` solves the same problem
exactly with CP-SAT (a boolean per candidate, team size and tier caps as
constraints), then solves again with "share at most ``size - 2`` members with
every team so far" to get a diverse set of strong teams for the battle
simulator to race.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import TeamMember

COUNTER = 0.6
"""A member counters a threat if it wins the 1-v-1 at least this often."""
MAX_COUNTED = 2
SOLO_WEIGHT = 0.5
PRUNE_TOP = 120
"""Candidates the solver keeps by strength, before adding per-band and per-threat picks."""
PRUNE_PER_BAND = 30
"""Strongest candidates kept from each BST band between tier caps, so the caps stay satisfiable."""
PRUNE_COUNTERS = 3
"""Best counters kept for each threat."""
SOLVER_WORKERS = 2
"""One per vCPU on the review machine."""
SCALE = 1_000_000
"""CP-SAT needs whole-number objective weights."""


class RecommenderError(RuntimeError):
    """No legal team exists under the rules (for example, the bans leave too few Pokémon)."""


@dataclass(frozen=True, eq=False)
class Problem:
    candidates: tuple[TeamMember, ...]
    """One set per legal Pokémon."""
    bst: np.ndarray
    """Base-stat total per candidate, for the tier caps."""
    win: np.ndarray
    """``win[c, t]``: candidate ``c``'s chance of beating threat ``t``."""
    weights: np.ndarray
    """How much each threat matters; sums to 1."""
    rules: LeagueRules

    @property
    def solo(self) -> np.ndarray:
        """Each candidate's average win chance against the threats."""
        return self.win @ self.weights


def team_score(problem: Problem, picks: Sequence[int]) -> float:
    picks = list(picks)
    counters = (problem.win[picks] >= COUNTER).sum(axis=0)
    coverage = problem.weights @ np.minimum(counters, MAX_COUNTED) / MAX_COUNTED
    return float(coverage + SOLO_WEIGHT * problem.solo[picks].sum() / problem.rules.team_size)


def build_problem(
    rules: LeagueRules,
    threats: Sequence[tuple[TeamMember, float]],
    model=None,
) -> Problem:
    """Sets for every Pokémon ``rules`` allow, scored against ``threats`` (e.g. ``PracticePool.threats()``)."""
    from core.pokeleague.catalog import pokemon_options
    from core.pokeleague.matchup import MatchupModel, snapshot
    from core.pokeleague.movesets import build_set

    data = snapshot()
    model = model or MatchupModel(data.pokemon, data.moves, data.chart, rules)
    threat_types = [(data.pokemon[m.pokemon].types, w) for m, w in threats]
    candidates = []
    for option in pokemon_options(rules):
        member = build_set(data.pokemon[option.name], data.learnsets.get(option.name, []), rules, data.chart, threat_types)
        if member.moves:
            candidates.append(member)
    weights = np.array([w for _, w in threats], dtype=float)
    return Problem(
        candidates=tuple(candidates),
        bst=np.array([data.pokemon[c.pokemon].stats.bst for c in candidates]),
        win=model.win_chance(candidates, [m for m, _ in threats]) if candidates else np.zeros((0, len(threats))),
        weights=weights / weights.sum(),
        rules=rules,
    )


def _fits(problem: Problem, picks: Sequence[int]) -> bool:
    return all(sum(problem.bst[i] > cap.bst_over for i in picks) <= cap.max for cap in problem.rules.tier_caps)


def _check_enough(problem: Problem) -> None:
    size, n = problem.rules.team_size, len(problem.candidates)
    if n < size:
        raise RecommenderError(f"Only {n} Pokémon are allowed under {problem.rules.name}; a team needs {size}.")


def _caps_error(problem: Problem) -> RecommenderError:
    return RecommenderError(
        f"The tier caps in {problem.rules.name} allow no team of {problem.rules.team_size}: "
        "too few allowed Pokémon are under their BST lines."
    )


def greedy_team(problem: Problem) -> list[int]:
    """Add the member that raises the score most, while the tier caps allow it."""
    _check_enough(problem)
    picks: list[int] = []
    while len(picks) < problem.rules.team_size:
        options = [c for c in range(len(problem.candidates)) if c not in picks and _fits(problem, [*picks, c])]
        if not options:
            raise _caps_error(problem)
        picks.append(max(options, key=lambda c: team_score(problem, [*picks, c])))
    return picks


def _prune(problem: Problem) -> list[int]:
    """The candidates worth giving the solver: strongest overall, per BST band, and per threat."""
    solo = problem.solo
    keep = set(np.argsort(-solo)[:PRUNE_TOP].tolist())
    lines = sorted({cap.bst_over for cap in problem.rules.tier_caps})
    band = np.searchsorted(lines, problem.bst, side="left")
    for b in np.unique(band):
        members = np.flatnonzero(band == b)
        keep.update(members[np.argsort(-solo[members])[:PRUNE_PER_BAND]].tolist())
    for t in range(problem.win.shape[1]):
        keep.update(np.argsort(-problem.win[:, t])[:PRUNE_COUNTERS].tolist())
    return sorted(keep)


def shortlist(
    problem: Problem,
    k: int = 16,
    time_limit: float = 10.0,
    hint: Sequence[int] | None = None,
) -> list[list[int]]:
    """Up to ``k`` strong, legal, different teams (candidate indices), best first, within ``time_limit`` seconds.

    ``hint`` (say, the greedy team) gives the solver a legal start, so even a
    tiny time limit returns a team. The first solve gets half the time.
    """
    from ortools.sat.python import cp_model

    _check_enough(problem)
    deadline = time.monotonic() + time_limit
    rules, size = problem.rules, problem.rules.team_size
    pool = sorted(set(_prune(problem)) | set(hint or ()))

    model = cp_model.CpModel()
    x = {c: model.new_bool_var(f"x{c}") for c in pool}
    model.add(sum(x.values()) == size)
    for cap in rules.tier_caps:
        model.add(sum(x[c] for c in pool if problem.bst[c] > cap.bst_over) <= cap.max)
    counters = problem.win[pool] >= COUNTER
    objective = []
    for t, weight in enumerate(problem.weights):
        covered = model.new_int_var(0, MAX_COUNTED, f"y{t}")
        model.add(covered <= sum(x[c] for c, ok in zip(pool, counters[:, t]) if ok))
        objective.append(round(SCALE * weight / MAX_COUNTED) * covered)
    solo = problem.solo
    objective += [round(SCALE * SOLO_WEIGHT * solo[c] / size) * x[c] for c in pool]
    model.maximize(sum(objective))
    for c in pool if hint else ():
        model.add_hint(x[c], c in hint)

    max_shared = size - 2 if size >= 3 else size - 1
    teams: list[list[int]] = []
    for i in range(k):
        remaining = deadline - time.monotonic()
        if remaining <= 0.05:
            break
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = remaining / 2 if i == 0 else remaining / (k - i)
        solver.parameters.num_workers = SOLVER_WORKERS
        status = solver.solve(model)
        if status == cp_model.INFEASIBLE and not teams:
            raise _caps_error(problem)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            break
        team = sorted(c for c in pool if solver.value(x[c]))
        teams.append(team)
        model.add(sum(x[c] for c in team) <= max_shared)
    if not teams and hint:
        teams = [sorted(hint)]  # out of time before the first solve: the hint is still legal
    return teams
