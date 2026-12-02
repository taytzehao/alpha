"""The battle race: successive halving in the engine, with common opponents and seeds."""

import threading

from core.pokeleague.deadline import Deadline
from core.pokeleague.engine import BattleSummary
from core.pokeleague.race import Standing, race, rank
from core.pokeleague.rules import load_rules
from core.pokeleague.team import Team, TeamMember

RULES = load_rules("season1")


def team(strength: int, margin: float = 0.0) -> Team:
    """A team whose lead's name carries how often it wins and its HP margin."""
    return Team(f"T{strength}", (TeamMember(f"mon-{strength}-{margin}", "a", ("m",)),))


OPPONENTS = [Team(f"O{i}", (TeamMember(f"foe-{i}", "a", ("m",)),)) for i in range(40)]


class FakeEngine:
    """Team of strength s beats opponent i with seed x when (i + x) % 10 < s."""

    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    def battles(self, p1, opponents, seeds, ai="random", timeout=None):
        _, strength, margin = p1[0]["species"].split("-")
        with self.lock:
            self.calls.append((p1[0]["species"], tuple(o[0]["species"] for o in opponents), tuple(seeds), ai))
        results = []
        for i, opponent in enumerate(opponents):
            foe = int(opponent[0]["species"].split("-")[1])
            for seed in seeds:
                won = (foe + seed) % 10 < int(strength)
                hp = float(margin) if not won else 0.5
                results.append(BattleSummary(i, seed, "p1" if won else "p2", 10, max(hp, 0), max(-hp, 0)))
        return results


def test_the_strongest_team_wins_the_race():
    teams = [team(s) for s in (3, 7, 5, 1)]

    result = race(teams, OPPONENTS, FakeEngine(), RULES, Deadline(60), rate=200)

    assert result.standings[0].team.name == "T7"
    assert [s.team.name for s in result.standings[:2]] == ["T7", "T5"]


def test_every_team_in_a_round_faces_the_same_opponents_and_seeds_under_both_ais():
    engine = FakeEngine()

    race([team(s) for s in (2, 4, 6, 8)], OPPONENTS, engine, RULES, Deadline(60), rate=200)

    first_round = engine.calls[:8]
    assert {ai for *_, ai in first_round} == {"random", "strongest"}
    for ai in ("random", "strongest"):
        assert len({(opponents, seeds) for _, opponents, seeds, a in first_round if a == ai}) == 1


def test_weaker_teams_are_dropped_each_round():
    engine = FakeEngine()

    result = race([team(s) for s in (2, 4, 6, 8)], OPPONENTS, engine, RULES, Deadline(60), rate=200)

    raced = [species for species, *_ in engine.calls]
    assert raced.count("mon-8-0.0") > raced.count("mon-2-0.0")
    assert result.rounds == 2


def test_hp_margin_breaks_ties_in_win_rate():
    close_loser = Standing(team(0, 0.4), battles=100, wins=0, margin_sum=-20.0)
    wiped_out = Standing(team(0, 0.0), battles=100, wins=0, margin_sum=-90.0)
    clear_winner = Standing(team(9), battles=100, wins=60, margin_sum=10.0)
    narrow = Standing(team(8), battles=100, wins=55, margin_sum=30.0)

    assert rank([wiped_out, close_loser, clear_winner, narrow]) == [narrow, clear_winner, close_loser, wiped_out]


def test_a_request_that_fails_once_is_retried():
    from core.pokeleague.engine import EngineError

    class FlakyEngine(FakeEngine):
        failed = False

        def battles(self, *args, **kwargs):
            if not self.failed:
                self.failed = True
                raise EngineError("worker restarted")
            return super().battles(*args, **kwargs)

    result = race([team(s) for s in (3, 7)], OPPONENTS, FlakyEngine(), RULES, Deadline(60), rate=200)

    assert result.standings[0].team.name == "T7"
    assert all(set(s.by_ai) == {"random", "strongest"} for s in result.standings)


def test_the_race_stops_at_its_deadline():
    class Clock:
        now = 0.0

        def __call__(self):
            return self.now

    clock = Clock()
    deadline = Deadline(10, clock=clock)

    class SlowEngine(FakeEngine):
        def battles(self, *args, **kwargs):
            clock.now += 3  # every request takes 3 seconds
            return super().battles(*args, **kwargs)

    result = race([team(s) for s in range(1, 9)], OPPONENTS, SlowEngine(), RULES, deadline, rate=200)

    assert clock.now <= 10 + 3 * 2  # at most the requests already in flight finish late
    assert result.standings  # whatever was raced is ranked
