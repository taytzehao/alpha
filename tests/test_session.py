from core.pokedex.filters import Filters
from core.pokedex.parser import Vocabulary
from core.pokedex.session import SearchSession
from tests import factories as f

VOCAB = Vocabulary(
    types=f.chart().types, names=["gengar"], settings=f.settings(), season=f.season()
)


def tag_labels(session):
    return [label for _, label in session.tags(VOCAB)]


def test_typing_previews_tags_without_committing_them():
    s = SearchSession()
    s.type("fast ghost gen")

    assert tag_labels(s) == []
    preview = s.effective(VOCAB)
    assert (preview.types, preview.min, preview.text) == (["ghost"], {"spe": 100}, "gen")


def test_enter_commits_tags_and_leaves_the_name_text_in_the_box():
    s = SearchSession()
    s.commit(VOCAB, "fast ghost gen")

    assert tag_labels(s) == ["Type: Ghost", "Speed ≥ 100"]
    assert s.query == "gen"
    assert s.input_version == 1


def test_backspace_in_an_empty_box_removes_the_last_tag():
    s = SearchSession()
    s.commit(VOCAB, "ghost legal")
    s.pop()

    assert tag_labels(s) == ["Type: Ghost"]


def test_removing_a_tag_by_id():
    s = SearchSession()
    s.commit(VOCAB, "ghost fast")
    s.remove("type:ghost")

    assert tag_labels(s) == ["Speed ≥ 100"]


def test_picking_a_suggestion_replaces_the_words_it_completes_and_commits():
    s = SearchSession()
    s.type("fast not weak to gr")
    s.pick(VOCAB, "not weak to ground", replace=4)

    assert tag_labels(s) == ["Speed ≥ 100", "Not weak to Ground"]
    assert s.query == ""


def test_tapping_a_help_example_adds_it_as_a_tag():
    s = SearchSession()
    s.type("gen")
    s.add_example(VOCAB, "fast")

    assert tag_labels(s) == ["Speed ≥ 100"]
    assert s.query == "gen"


def test_filter_sheet_edits_a_draft_and_applying_replaces_the_tags():
    s = SearchSession()
    s.commit(VOCAB, "ghost gen")
    draft = s.draft(VOCAB)
    draft.types.append("poison")
    draft.text = "gar"

    assert tag_labels(s) == ["Type: Ghost"]  # the draft is a copy
    s.apply_sheet(draft)
    assert tag_labels(s) == ["Type: Ghost", "Type: Poison"]
    assert s.query == "gar"


def test_find_like_starts_a_fresh_search():
    s = SearchSession()
    s.commit(VOCAB, "ghost gen")
    s.start_like("gengar")

    assert tag_labels(s) == ["Like Gengar"]
    assert s.query == ""


def test_sort_survives_tag_changes():
    s = SearchSession(filters=Filters(types=["ghost"], sort="spe"))
    s.remove("type:ghost")

    assert s.filters.sort == "spe"


def test_bar_events_carry_the_box_text_so_a_late_keystroke_is_not_lost():
    s = SearchSession()
    s.type("fast")

    assert s.handle(VOCAB, {"type": "commit", "text": "fast ghost"}) is None
    assert tag_labels(s) == ["Type: Ghost", "Speed ≥ 100"]


def test_bar_events_map_to_session_actions():
    s = SearchSession()
    s.handle(VOCAB, {"type": "type", "text": "not weak to gr"})
    s.handle(VOCAB, {"type": "pick", "text": "not weak to gr", "key": "not weak to ground", "replace": 4})
    s.handle(VOCAB, {"type": "example", "text": "", "example": "legal"})
    s.handle(VOCAB, {"type": "remove", "text": "", "id": "not_weak:ground"})
    assert tag_labels(s) == ["Legal in S1"]

    s.handle(VOCAB, {"type": "pop", "text": ""})
    assert tag_labels(s) == []
    assert s.handle(VOCAB, {"type": "filters", "text": ""}) == "open_filters"
