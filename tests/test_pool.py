from collections import Counter

import pytest

from core.pokeleague.pool import MIN_BST, PracticePool, generate_pool, load_pool, save_pool
from core.pokeleague.rules import parse_rules
from core.pokeleague.team import Team, TeamMember, validate_team
from data.pokedex_store import load_final_evolutions, load_pokemon

OPEN_RULES = parse_rules({"season": "POOL", "name": "Practice pool"})


@pytest.fixture(scope="module")
def small_pool():
    return generate_pool(n_teams=8, seed=3)


def test_a_quarter_of_the_teams_are_held_out(small_pool):
    assert (len(small_pool.train), len(small_pool.test)) == (6, 2)


def test_teams_are_six_distinct_strong_fully_evolved_pokemon_with_legal_sets(small_pool):
    bst = {p.name: p.stats.bst for p in load_pokemon()}
    final = load_final_evolutions()

    for team in small_pool.train + small_pool.test:
        names = [m.pokemon for m in team.members]
        assert len(set(names)) == 6
        assert all(n in final and bst[n] >= MIN_BST for n in names)
        assert validate_team(team, OPEN_RULES) == []


def test_the_same_seed_gives_the_same_pool(small_pool):
    assert generate_pool(n_teams=8, seed=3) == small_pool
    assert generate_pool(n_teams=8, seed=4) != small_pool


def test_a_pool_survives_a_round_trip_through_its_file(small_pool, tmp_path):
    path = tmp_path / "pool.json"
    save_pool(small_pool, path)

    assert load_pool(path) == small_pool


def test_threats_are_train_members_weighted_by_how_often_they_appear():
    garchomp = TeamMember("garchomp", "rough-skin", ("earthquake",))
    gengar = TeamMember("gengar", "cursed-body", ("shadow-ball",))
    held_out = TeamMember("volcarona", "flame-body", ("bug-buzz",))
    pool = PracticePool(
        train=(Team("A", (garchomp, gengar)), Team("B", (garchomp,))),
        test=(Team("C", (held_out,)),),
    )

    assert pool.threats() == [(garchomp, 2 / 3), (gengar, 1 / 3)]


def test_the_committed_pool_has_200_teams_and_varied_members():
    pool = load_pool()

    assert (len(pool.train), len(pool.test)) == (150, 50)
    counts = Counter(m.pokemon for t in pool.train for m in t.members)
    assert len(counts) > 150


def test_a_smaller_format_cuts_every_practice_team_to_its_first_members():
    pool = load_pool()

    trio = pool.sized(3)

    assert all(len(team.members) == 3 for team in trio.train + trio.test)
    assert trio.train[0].members == pool.train[0].members[:3]
    assert pool.sized(6) == pool
