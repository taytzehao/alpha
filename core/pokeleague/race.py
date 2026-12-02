"""The battle race: let the simulator pick the best of the shortlisted teams.

Successive halving. Each round, every surviving team battles the same practice
opponents with the same seeds (common random numbers, so luck hits every team
alike) under both AIs, since we don't know how the league's engine plays. The
better half goes through. Each round's size comes from the time left and the
measured battles per second, so the race ends on time whatever the machine.

Teams are ranked by win rate. Win rates within noise of each other
(1/√battles, about two standard errors) count as tied, and ties go to the larger
average HP margin, so a team that loses narrowly beats one that is wiped out.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from core.pokeleague.deadline import Deadline
from core.pokeleague.engine import EngineError
from core.pokeleague.rules import LeagueRules
from core.pokeleague.showdown import to_showdown_team
from core.pokeleague.team import Team

AIS = ("random", "strongest")
IN_FLIGHT = 2
"""Engine requests at once: one per engine worker."""
MIN_BATTLES = 8
"""A round smaller than this per team and AI says nothing; stop instead."""
MAX_BATTLES = 5_000
"""Most battles per team and AI in one round; more barely changes the ranking."""
RETRIES = 1
"""A failed request is sent once more: the engine restarts a worker that dies."""


@dataclass
class Standing:
    team: Team
    battles: int = 0
    wins: int = 0
    margin_sum: float = 0.0
    by_ai: dict[str, list[int]] = field(default_factory=dict, compare=False)
    """AI -> [wins, battles]."""

    @property
    def win_rate(self) -> float:
        return self.wins / self.battles if self.battles else 0.0

    @property
    def mean_margin(self) -> float:
        return self.margin_sum / self.battles if self.battles else -1.0


@dataclass
class RaceResult:
    standings: list[Standing]
    """Best first."""
    battles: int
    rounds: int
    rate: float
    """Battles per second measured during the race."""


def rank(standings: Sequence[Standing]) -> list[Standing]:
    """Best first: by win rate, with near-equal win rates ordered by HP margin."""
    remaining = sorted(standings, key=lambda s: -s.win_rate)
    ranked: list[Standing] = []
    while remaining:
        leader = remaining[0]
        noise = 1 / math.sqrt(max(leader.battles, 1))
        group = [s for s in remaining if leader.win_rate - s.win_rate <= noise]
        ranked += sorted(group, key=lambda s: -s.mean_margin)
        remaining = [s for s in remaining if s not in group]
    return ranked


def race(
    teams: Sequence[Team],
    opponents: Sequence[Team],
    engine,
    rules: LeagueRules,
    deadline: Deadline,
    *,
    rate: float = 100.0,
    until: float = 0.0,
    ais: Sequence[str] = AIS,
    seed: int = 0,
) -> RaceResult:
    """Race ``teams`` against ``opponents`` until one is left or only ``until`` seconds remain."""
    rng = random.Random(seed)
    sets = [to_showdown_team(t, rules) for t in teams]
    foes = [to_showdown_team(t, rules) for t in opponents]
    standings = [Standing(t) for t in teams]
    survivors = list(range(len(teams)))
    eliminated: list[int] = []
    rounds_left = max(1, math.ceil(math.log2(len(teams)))) if teams else 0
    rounds = battles = 0
    elapsed = 0.0

    while survivors and not (len(survivors) == 1 and rounds):
        per_ai = int((deadline.remaining() - until) * rate / rounds_left / len(survivors) / len(ais))
        per_ai = min(per_ai, MAX_BATTLES)
        if per_ai < MIN_BATTLES:
            break
        picked = rng.sample(range(len(foes)), min(per_ai, len(foes)))
        seeds = [rng.randrange(2**32) for _ in range(math.ceil(per_ai / len(picked)))]
        round_foes = [foes[i] for i in picked]

        def play(job: tuple[int, str]):
            index, ai = job
            for _ in range(1 + RETRIES):
                if deadline.remaining() <= until:
                    break
                try:
                    return index, ai, engine.battles(sets[index], round_foes, seeds, ai=ai, timeout=deadline.remaining() + 5)
                except EngineError:
                    continue
            return index, ai, None

        started = deadline.elapsed()
        jobs = [(i, ai) for i in survivors for ai in ais]
        with ThreadPoolExecutor(IN_FLIGHT) as pool:
            outcomes = list(pool.map(play, jobs))
        finished = True
        for index, ai, results in outcomes:
            if results is None:
                finished = False
                continue
            s = standings[index]
            wins = sum(r.won for r in results)
            s.battles += len(results)
            s.wins += wins
            s.margin_sum += sum(r.margin for r in results)
            totals = s.by_ai.setdefault(ai, [0, 0])
            totals[0] += wins
            totals[1] += len(results)
            battles += len(results)
        rounds += 1
        elapsed += deadline.elapsed() - started
        rate = battles / elapsed if elapsed > 0 else rate
        if not finished:
            break
        ranked = [standings.index(s) for s in rank([standings[i] for i in survivors])]
        keep = math.ceil(len(ranked) / 2) if len(ranked) > 1 else 1
        survivors, eliminated = ranked[:keep], ranked[keep:] + eliminated
        rounds_left = max(1, rounds_left - 1)

    ordered = rank([standings[i] for i in survivors]) + [standings[i] for i in eliminated]
    return RaceResult(standings=ordered, battles=battles, rounds=rounds, rate=rate)
