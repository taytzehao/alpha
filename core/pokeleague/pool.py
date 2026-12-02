"""A practice pool standing in for the league's opponent teams, which the brief keeps secret.

The brief says that pool is strong: "evolved, competitive Pokémon". So each
practice team is six distinct fully evolved Pokémon with a base-stat total of at
least ``MIN_BST``, legendaries included (opponents ignore the league's rules),
drawn with a weight that rises with BST up to 600. Each gets ``build_set``'s set.

A quarter of the teams are held out: the recommender never sees them, so the
win rate against them is an honest estimate.

The pool is generated once and committed, so every run scores against the same
opponents::

    python -m core.pokeleague.pool --build
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

from core.pokeleague.team import Team, TeamMember

POOL_FILE = Path(__file__).resolve().parents[2] / "data" / "practice_pool.json"
MIN_BST = 470
"""Roughly where fully evolved, battle-worthy Pokémon start."""
WEIGHT_CAP_BST = 600
"""Above this, a higher BST no longer makes a Pokémon more likely to be drawn."""


@dataclass(frozen=True)
class PracticePool:
    train: tuple[Team, ...]
    """Teams the recommender trains and races against."""
    test: tuple[Team, ...]
    """Held-out teams, only for estimating the win rate."""

    def threats(self) -> list[tuple[TeamMember, float]]:
        """Each distinct training member, weighted by its share of appearances (weights sum to 1)."""
        counts = Counter(m for team in self.train for m in team.members)
        total = sum(counts.values())
        return [(member, n / total) for member, n in counts.items()]

    def sized(self, team_size: int) -> PracticePool:
        """The pool for a season of smaller teams: each team keeps its first ``team_size`` members."""

        def cut(teams: tuple[Team, ...]) -> tuple[Team, ...]:
            return tuple(replace(t, members=t.members[:team_size]) for t in teams)

        return PracticePool(cut(self.train), cut(self.test))


def generate_pool(n_teams: int = 200, seed: int = 1, holdout: float = 0.25) -> PracticePool:
    from data.pokedex_store import load_final_evolutions, load_learnsets, load_pokemon, load_type_chart

    from core.pokeleague.movesets import build_set

    final = load_final_evolutions()
    candidates = [p for p in load_pokemon() if p.name in final and p.stats.bst >= MIN_BST]
    weights = [min(p.stats.bst, WEIGHT_CAP_BST) - MIN_BST + 10 for p in candidates]
    learnsets, chart = load_learnsets(), load_type_chart()
    sets: dict[str, TeamMember] = {}

    rng = random.Random(seed)
    teams = []
    for i in range(n_teams):
        picked: list = []
        while len(picked) < 6:
            p = rng.choices(candidates, weights)[0]
            if p not in picked:
                picked.append(p)
        members = []
        for p in picked:
            if p.name not in sets:
                sets[p.name] = build_set(p, learnsets[p.name], None, chart)
            members.append(sets[p.name])
        teams.append(Team(f"Practice {i + 1}", tuple(members)))

    n_test = round(n_teams * holdout)
    return PracticePool(train=tuple(teams[n_test:]), test=tuple(teams[:n_test]))


def _team_json(team: Team) -> dict:
    return {
        "name": team.name,
        "team": [{"pokemon": m.pokemon, "ability": m.ability, "moves": list(m.moves)} for m in team.members],
    }


def _team(data: dict) -> Team:
    return Team(data["name"], tuple(TeamMember(m["pokemon"], m["ability"], tuple(m["moves"])) for m in data["team"]))


def save_pool(pool: PracticePool, path: Path = POOL_FILE) -> None:
    """One team per line, so the file stays small and diffs stay readable."""

    def teams(part: tuple[Team, ...]) -> str:
        return ",\n".join("  " + json.dumps(_team_json(t)) for t in part)

    Path(path).write_text('{"train": [\n' + teams(pool.train) + '\n], "test": [\n' + teams(pool.test) + "\n]}\n")


def load_pool(path: Path = POOL_FILE) -> PracticePool:
    data = json.loads(Path(path).read_text())
    return PracticePool(train=tuple(map(_team, data["train"])), test=tuple(map(_team, data["test"])))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--build", action="store_true", help=f"generate the pool and write {POOL_FILE.name}")
    parser.add_argument("--teams", type=int, default=200)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    if not args.build:
        parser.error("nothing to do: pass --build")
    pool = generate_pool(args.teams, args.seed)
    save_pool(pool)
    print(f"Wrote {len(pool.train)} training and {len(pool.test)} held-out teams to {POOL_FILE}")


if __name__ == "__main__":
    main()
