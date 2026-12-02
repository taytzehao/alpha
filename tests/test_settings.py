import pytest

from core.pokedex.settings import load_settings


def test_config_file_sets_search_word_thresholds():
    s = load_settings()

    fast = next(w for w in s.stat_words if "fast" in w.words)
    assert (fast.stat, fast.min, fast.max) == ("spe", 100, None)
    slow = next(w for w in s.stat_words if "slow" in w.words)
    assert (slow.stat, slow.min, slow.max) == ("spe", None, 60)
    assert s.roles["bulky"].threshold == 270
    assert s.roles["special"].label == "Special attacker"


def test_ratings_pick_the_first_row_reached():
    s = load_settings()

    assert s.rate("speed", 130).word == "Very fast"
    assert s.rate("speed", 100).word == "Fast"
    assert s.rate("speed", 5).word == "Slow"


def test_unknown_role_is_rejected():
    from core.pokedex.settings import PokedexSettings

    with pytest.raises(ValueError, match="sweeper"):
        PokedexSettings.from_dict({"roles": {"sweeper": {"label": "x", "words": []}}})
