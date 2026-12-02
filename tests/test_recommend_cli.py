import json
import socket

import pytest

from core.pokeleague.engine import BattleSummary
from core.pokeleague.pool import PracticePool, load_pool
from core.pokeleague.recommend import estimate, main, resolve_rules, write_atomic
from core.pokeleague.rules import RulesError, load_rules, parse_rules
from core.pokeleague.team import Team, TeamMember, validate_team

S1 = load_rules("season1")


def test_rules_come_from_a_season_name_or_a_json_file(tmp_path):
    path = tmp_path / "season2.json"
    path.write_text('{"season": "S2", "name": "Season 2", "level": 100}')

    assert resolve_rules("season1") == S1
    assert resolve_rules(str(path)).level == 100
    with pytest.raises(RulesError):
        resolve_rules("season99")


def test_files_are_replaced_whole(tmp_path):
    path = tmp_path / "team.json"

    write_atomic(path, {"season": "S1"})
    write_atomic(path, {"season": "S2"})

    assert json.loads(path.read_text()) == {"season": "S2"}
    assert [p.name for p in tmp_path.iterdir()] == ["team.json"]


def test_written_files_are_readable_by_everyone_like_any_other_file(tmp_path):
    path = tmp_path / "team.json"

    write_atomic(path, {"season": "S1"})

    assert path.stat().st_mode & 0o777 == 0o644


class EvenSeedsWin:
    def battles(self, p1, opponents, seeds, ai="random", timeout=None):
        return [
            BattleSummary(i, seed, "p1" if (seed + i + (ai == "strongest")) % 2 == 0 else "p2", 9, 0.5, 0.0)
            for i in range(len(opponents))
            for seed in seeds
        ]


def test_the_estimate_plays_every_held_out_team_under_both_ais():
    foe = Team("Foe", (TeamMember("garchomp", "rough-skin", ("earthquake",)),))
    pool = PracticePool(train=(), test=(foe,) * 10)
    team = Team("AI", (TeamMember("gengar", "cursed-body", ("shadow-ball",)),))

    result = estimate(team, S1, pool, EvenSeedsWin(), seeds=4)

    assert set(result) == {"random", "strongest", "both"}
    for ai in ("random", "strongest", "both"):
        low, rate, high = result[ai]["low"], result[ai]["win_rate"], result[ai]["high"]
        assert low <= rate <= high
    assert result["both"]["battles"] == 2 * 10 * 4


def test_the_estimate_meets_opponents_of_the_season_s_team_size():
    trio = parse_rules({"season": "T", "name": "Trio", "team_size": 3})
    sizes = set()

    class SizeRecorder(EvenSeedsWin):
        def battles(self, p1, opponents, seeds, ai="random", timeout=None):
            sizes.update(len(o) for o in opponents)
            return super().battles(p1, opponents, seeds, ai, timeout)

    team = Team("AI", (TeamMember("gengar", "cursed-body", ("shadow-ball",)),))
    estimate(team, trio, load_pool(), SizeRecorder(), seeds=1)

    assert sizes == {3}


def test_the_builder_writes_a_legal_team_file_even_without_an_engine(tmp_path, monkeypatch, capsys):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        monkeypatch.setenv("ENGINE_URL", f"http://127.0.0.1:{sock.getsockname()[1]}")
    out = tmp_path / "season1-team.json"

    assert main(["--rules", "season1", "--budget", "5", "--out", str(out)]) == 0

    exported = json.loads(out.read_text())
    team = Team("AI", tuple(TeamMember(m["pokemon"], m["ability"], tuple(m["moves"])) for m in exported["team"]))
    assert exported["season"] == "S1"
    assert validate_team(team, S1) == []
    assert "unreachable" in capsys.readouterr().out
