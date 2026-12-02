"""Choosing teams from the matchup table: greedy, and the CP-SAT shortlist."""

from itertools import combinations

import numpy as np
import pytest

from core.pokeleague.pool import load_pool
from core.pokeleague.rules import load_rules, parse_rules
from core.pokeleague.search import Problem, RecommenderError, build_problem, greedy_team, shortlist, team_score
from core.pokeleague.team import Team, TeamMember, validate_team

RULES = parse_rules({
    "season": "T",
    "name": "Test",
    "tier_caps": [{"bst_over": 550, "max": 1}, {"bst_over": 500, "max": 2}],
})


def small_problem(rules=RULES, drop=()) -> Problem:
    """10 candidates, 8 threats, a seeded win table; candidates 0-3 are over BST 500."""
    rng = np.random.default_rng(7)
    keep = [i for i in range(10) if i not in drop]
    win = rng.uniform(0, 1, (10, 8))[keep]
    bst = np.array([600, 560, 520, 510, 500, 480, 470, 460, 450, 440])[keep]
    members = tuple(TeamMember(f"mon-{i}", "ability", ("move",)) for i in keep)
    weights = np.full(8, 1 / 8)
    return Problem(members, bst, win, weights, rules)


def legal(problem: Problem, picks) -> bool:
    caps = problem.rules.tier_caps
    return len(set(picks)) == problem.rules.team_size and all(
        sum(problem.bst[i] > cap.bst_over for i in picks) <= cap.max for cap in caps
    )


def brute_force_best(problem: Problem) -> float:
    return max(
        team_score(problem, picks)
        for picks in combinations(range(len(problem.candidates)), problem.rules.team_size)
        if legal(problem, picks)
    )


def test_the_shortlist_starts_with_the_best_legal_team():
    problem = small_problem()

    [best, *_] = shortlist(problem, k=1, time_limit=5)

    assert legal(problem, best)
    assert team_score(problem, best) == pytest.approx(brute_force_best(problem))


def test_greedy_is_legal_and_no_better_than_the_best():
    problem = small_problem()

    picks = greedy_team(problem)

    assert legal(problem, picks)
    assert team_score(problem, picks) <= brute_force_best(problem) + 1e-9


def test_shortlisted_teams_are_legal_and_differ_by_at_least_two_members():
    problem = small_problem()

    teams = shortlist(problem, k=4, time_limit=5)

    assert len(teams) == 4
    assert all(legal(problem, t) for t in teams)
    for a, b in combinations(teams, 2):
        assert len(set(a) & set(b)) <= 4


def test_banning_a_member_of_the_best_team_can_only_lower_the_score():
    problem = small_problem()
    [best] = shortlist(problem, k=1, time_limit=5)
    banned = problem.candidates[best[0]].pokemon

    without = small_problem(drop=(int(banned.split("-")[1]),))
    [next_best] = shortlist(without, k=1, time_limit=5)

    assert banned not in {without.candidates[i].pokemon for i in next_best}
    assert team_score(without, next_best) <= team_score(problem, best)
    assert team_score(without, next_best) == pytest.approx(brute_force_best(without))


def test_rules_that_leave_too_few_pokemon_are_explained():
    tiny = small_problem(drop=range(5))

    with pytest.raises(RecommenderError, match="Only 5 Pokémon"):
        greedy_team(tiny)


def test_tier_caps_that_allow_no_team_are_explained():
    strict = parse_rules({"season": "T", "name": "Test", "tier_caps": [{"bst_over": 450, "max": 3}]})
    problem = small_problem(strict)  # only 2 candidates are at or under BST 450

    with pytest.raises(RecommenderError, match="tier caps"):
        greedy_team(problem)
    with pytest.raises(RecommenderError, match="tier caps"):
        shortlist(problem, k=1, time_limit=5)


def test_season_1_teams_from_the_real_data_are_legal():
    rules = load_rules("season1")
    problem = build_problem(rules, load_pool().threats())

    teams = [greedy_team(problem), *shortlist(problem, k=2, time_limit=5)]

    for picks in teams:
        team = Team("AI", tuple(problem.candidates[i] for i in picks))
        assert validate_team(team, rules) == []


def test_with_the_greedy_team_as_a_hint_even_a_tiny_time_limit_gives_a_team():
    rules = load_rules("season1")
    problem = build_problem(rules, load_pool().threats())
    greedy = greedy_team(problem)

    teams = shortlist(problem, k=4, time_limit=0.05, hint=greedy)

    assert teams
    assert team_score(problem, teams[0]) >= team_score(problem, greedy) - 1e-6
