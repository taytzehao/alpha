"""Rehearsals for the review's unseen Season 2: each example ruleset gives a legal team."""

import socket
from pathlib import Path

import pytest

from core.pokeleague.pool import load_pool
from core.pokeleague.recommend import resolve_rules
from core.pokeleague.recommender import recommend
from core.pokeleague.team import validate_team

EXAMPLES = sorted((Path(__file__).resolve().parents[1] / "config" / "seasons" / "examples").glob("*.json"))


class NoEngine:
    def healthy(self):
        return False


def test_there_are_examples_to_rehearse_with():
    assert len(EXAMPLES) >= 3


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.stem for p in EXAMPLES])
def test_each_example_gives_a_legal_team_from_the_solver(path):
    rules = resolve_rules(str(path))

    result = recommend(rules, budget_s=5, engine=NoEngine(), pool=load_pool())

    assert len(result.team.members) == rules.team_size
    assert validate_team(result.team, rules) == []
