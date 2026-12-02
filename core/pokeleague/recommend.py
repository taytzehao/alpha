"""Build the recommended team for a ruleset from the command line, and estimate its win rate.

    python -m core.pokeleague.recommend --rules season1 --budget 100
    python -m core.pokeleague.recommend --rules path/to/season2.json --budget 100 --out team.json
    python -m core.pokeleague.recommend --rules season1 --budget 1800 --estimate

The team file (default: ``season1-team.json`` for season S1) is rewritten each
time the recommender finds a better legal team, so a legal file exists from the
first second, even if the run is stopped. A run report with phase timings goes
next to it (``…-report.json``).

``--estimate`` then plays the team against the practice pool's held-out teams,
which the recommender never saw, under both AIs. The range is a 95% interval
over opponents: battles against the same opponent are not independent.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import signal
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from core.pokeleague.engine import BattleEngine
from core.pokeleague.pool import PracticePool, load_pool
from core.pokeleague.race import AIS
from core.pokeleague.recommender import RecommenderError, recommend
from core.pokeleague.rules import LeagueRules, RulesError, load_rules, parse_rules_json
from core.pokeleague.showdown import to_showdown_team
from core.pokeleague.team import Team, export_filename, export_team

BACKSTOP_S = 10
"""If the run is still going this long after its budget, stop it; the file on disk stands."""


def resolve_rules(rules: str) -> LeagueRules:
    """A season name from ``config/seasons`` (``season1``) or a path to a rules JSON file."""
    path = Path(rules)
    if path.suffix == ".json" or path.is_file():
        if not path.is_file():
            raise RulesError([f"No rules file at {path}."])
        return parse_rules_json(path.read_bytes())
    return load_rules(rules)


def write_atomic(path: Path, data: Any) -> None:
    """Write JSON to a temporary file beside ``path``, then swap it in, so ``path`` is never half-written."""
    path = Path(path)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=f".{path.name}.", delete=False) as tmp:
        json.dump(data, tmp, indent=2)
        tmp.write("\n")
    os.chmod(tmp.name, 0o644)  # temporary files start private to their owner
    os.replace(tmp.name, path)


def _interval(per_opponent: list[float]) -> tuple[float, float, float]:
    n = len(per_opponent)
    mean = sum(per_opponent) / n
    spread = math.sqrt(sum((x - mean) ** 2 for x in per_opponent) / (n - 1)) if n > 1 else 0.5
    half = 1.96 * spread / math.sqrt(n)
    return max(0.0, mean - half), mean, min(1.0, mean + half)


def estimate(team: Team, rules: LeagueRules, pool: PracticePool, engine, seeds: int = 10) -> dict[str, dict]:
    """Win rate against the held-out teams, per AI and overall, with a 95% interval over opponents."""
    sets = to_showdown_team(team, rules)
    foes = [to_showdown_team(t, rules) for t in pool.sized(rules.team_size).test]
    by_opponent: dict[str, list[list[bool]]] = {}
    for ai in AIS:
        results = engine.battles(sets, foes, list(range(1, seeds + 1)), ai=ai, timeout=600)
        by_opponent[ai] = [[r.won for r in results if r.opponent == i] for i in range(len(foes))]
    by_opponent["both"] = [sum((by_opponent[ai][i] for ai in AIS), []) for i in range(len(foes))]

    out = {}
    for key, games in by_opponent.items():
        low, rate, high = _interval([sum(g) / len(g) for g in games])
        out[key] = {"win_rate": rate, "low": low, "high": high, "battles": sum(map(len, games))}
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rules", default=os.environ.get("POKELEAGUE_SEASON", "season1"))
    parser.add_argument("--budget", type=float, default=100, help="seconds (default 100)")
    parser.add_argument("--out", type=Path, help="team file (default: season<N>-team.json)")
    parser.add_argument("--name", default="AI team")
    parser.add_argument("--estimate", action="store_true", help="estimate the win rate on held-out teams")
    parser.add_argument("--seeds", type=int, default=10, help="battles per held-out team and AI (default 10)")
    args = parser.parse_args(argv)

    try:
        rules = resolve_rules(args.rules)
    except RulesError as error:
        print("Can't use these rules: " + " ".join(error.errors), file=sys.stderr)
        return 2
    out = args.out or Path(export_filename(rules))
    report_path = out.with_name(out.stem + "-report.json")

    def on_improve(team: Team, source: str) -> None:
        write_atomic(out, export_team(team, rules))
        print(f"{source:>7}: {', '.join(m.pokemon for m in team.members)}", flush=True)

    def backstop(signum, frame):
        print(f"Out of time: {out} holds the last legal team.", file=sys.stderr)
        raise SystemExit(0)

    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, backstop)
        signal.alarm(int(args.budget + BACKSTOP_S))
    pool, engine = load_pool(), BattleEngine.from_env()
    try:
        result = recommend(rules, name=args.name, budget_s=args.budget, engine=engine, pool=pool, on_improve=on_improve)
    except RecommenderError as error:
        print(f"No legal team: {error}", file=sys.stderr)
        return 1
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)

    report: dict[str, Any] = {"rules": asdict(rules), "team": export_team(result.team, rules), **asdict(result.report)}
    r = result.report
    if r.note:
        print(r.note)
    print(f"Done in {r.phases.get('done', 0):.1f}s: {r.candidates} sets, {r.shortlisted} shortlisted, "
          f"{r.battles} battles in {r.rounds} rounds at {r.rate:.0f}/s.")
    if args.estimate and engine.healthy():
        report["estimate"] = estimate(result.team, rules, pool, engine, seeds=args.seeds)
        for ai, e in report["estimate"].items():
            print(f"Held-out win rate ({ai}): {e['win_rate']:.0%} (95% range {e['low']:.0%}–{e['high']:.0%}, "
                  f"{e['battles']} battles)")
    write_atomic(report_path, report)
    print(f"Wrote {out} and {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
