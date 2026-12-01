from core.pokedex.filters import Clause
from core.pokedex.parser import Vocabulary, replace_tail
from tests import factories as f

VOCAB = Vocabulary(
    types=f.chart().types,
    names=["gastly", "gengar", "mr-mime", "genesect"],
    settings=f.settings(),
    season=f.season(),
)


def labels(query):
    return [VOCAB.label(c) for c in VOCAB.parse(query).clauses]


def test_known_words_become_tags_and_the_rest_searches_names():
    parsed = VOCAB.parse("fast ghost gen")

    assert [VOCAB.label(c) for c in parsed.clauses] == ["Speed ≥ 100", "Type: Ghost"]
    assert parsed.text == "gen"


def test_matching_is_case_insensitive():
    assert labels("FAST Ghost") == ["Speed ≥ 100", "Type: Ghost"]


def test_longest_phrase_wins():
    assert labels("very fast special attacker") == ["Speed ≥ 120", "Special attacker"]
    assert labels("slow bulky") == ["Speed ≤ 60", "Bulky"]


def test_not_weak_to_and_like_phrases():
    parsed = VOCAB.parse("like gengar not weak to ground")

    assert parsed.clauses == [Clause("like", "gengar"), Clause("not_weak", "ground")]
    assert parsed.text == ""


def test_like_accepts_names_typed_with_spaces():
    assert VOCAB.parse("like mr mime").clauses == [Clause("like", "mr-mime")]
    assert VOCAB.parse("similar to mr-mime").clauses == [Clause("like", "mr-mime")]
    assert labels("like mr mime") == ["Like Mr. Mime"]


def test_legal_uses_the_season_id():
    assert labels("legal") == ["Legal in S1"]
    assert labels("legal in s1") == ["Legal in S1"]


def test_stat_syntax_becomes_inclusive_bounds():
    assert labels("spe>100") == ["Speed ≥ 101"]
    assert labels("bst<=500") == ["BST ≤ 500"]
    assert labels("atk >= 120") == ["Atk ≥ 120"]
    assert labels("speed<60") == ["Speed ≤ 59"]


def test_suggests_tags_that_start_with_the_last_word():
    s = VOCAB.suggest("fast gh")

    assert [i.label for i in s.items] == ["Type: Ghost"]
    assert s.items[0].key == "ghost"
    assert s.replace == 1


def test_suggests_multi_word_phrases():
    s = VOCAB.suggest("not weak to gr")

    assert [i.label for i in s.items] == ["Not weak to Ground", "Not weak to Grass"]
    assert s.replace == 4


def test_suggests_one_entry_per_tag_even_with_synonyms():
    assert [i.label for i in VOCAB.suggest("like ge").items] == ["Like Gengar", "Like Genesect"]


def test_does_not_suggest_tags_already_typed_or_from_one_letter():
    assert VOCAB.suggest("fast").items == []
    assert VOCAB.suggest("fast g").items == []


def test_replace_tail_swaps_the_last_words_for_a_suggestion():
    assert replace_tail("fast not weak to gr", 4, "not weak to ground") == "fast not weak to ground"
