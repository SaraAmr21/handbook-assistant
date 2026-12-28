from handbook_assistant.store import fuse


def test_item_in_both_rankings_wins():
    assert fuse([["a", "b"], ["c", "b"]])[0] == "b"


def test_every_item_appears_once():
    assert sorted(fuse([["a", "b"], ["c", "b"]])) == ["a", "b", "c"]


def test_one_empty_ranking_keeps_the_other_order():
    # Keyword search can find nothing, and the results must still come through.
    assert fuse([["a", "b", "c"], []]) == ["a", "b", "c"]
