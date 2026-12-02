"""The recommender with a real engine, on every example ruleset.

Start one with ``docker compose up engine`` and run with ``ENGINE_URL=http://localhost:3000``.
"""

import os
import time

import pytest

from core.pokeleague.engine import BattleEngine
from core.pokeleague.pool import load_pool
from core.pokeleague.recommend import resolve_rules
from core.pokeleague.recommender import recommend
from core.pokeleague.team import validate_team
from tests.test_example_rulesets import EXAMPLES

pytestmark = pytest.mark.skipif("ENGINE_URL" not in os.environ, reason="needs a running engine: set ENGINE_URL")

BUDGET = 20


@pytest.mark.parametrize("path", EXAMPLES, ids=[p.stem for p in EXAMPLES])
def test_the_race_returns_a_legal_team_within_its_budget(path):
    rules = resolve_rules(str(path))
    started = time.monotonic()

    result = recommend(rules, budget_s=BUDGET, engine=BattleEngine.from_env(), pool=load_pool())

    assert time.monotonic() - started < BUDGET + 2
    assert result.report.source == "race" and result.report.battles > 0
    assert validate_team(result.team, rules) == []
