import pytest

from src.core.library_runs import CLEAR_SCORE, Hit, find_songs

WEAK = CLEAR_SCORE - 0.05

TITLES = {1: "Forgiven", 2: "Why", 3: "Forgiven (Original Extended)", 4: "Hardventure",
          5: "Hardventure technoboy remix", 6: "Chawicha", 7: "Cha Wi Cha!",
          8: "Put Da Needle On Da Record", 9: "PUT THE NEEDLE ON THE RECORD"}


def playing(file_id, positions, score=0.4, starts_at=0, rate=1.0):
    """Coincidencias de un archivo que empieza a sonar en `starts_at` y avanza a su ritmo."""
    return {position: Hit(file_id, score, (position - starts_at) * rate, rate) for position in positions}


def find(*tracks, positions=range(0, 600, 30)):
    hits = {position: [track[position] for track in tracks if position in track] for position in positions}
    return find_songs(hits, TITLES)


def test_clips_that_advance_through_the_file_are_accepted():
    assert find(playing(1, [60, 90, 120], WEAK)) == {60: 1, 90: 1, 120: 1}


def test_a_loose_weak_hit_is_not_accepted():
    assert find(playing(1, [60], WEAK)) == {}


def test_a_single_clear_hit_is_accepted():
    assert find(playing(1, [60], CLEAR_SCORE)) == {60: 1}


def test_a_loop_that_does_not_advance_is_not_a_song():
    same_second = {position: Hit(1, WEAK, 45, 1.0) for position in (60, 90, 120)}
    assert find(same_second) == {}


@pytest.mark.parametrize("rate", [0.9, 1.0, 1.2])
def test_a_song_can_be_sped_up(rate):
    assert find(playing(1, [60, 90], WEAK, rate=rate)) == {60: 1, 90: 1}


def test_the_advance_has_to_match_the_speed():
    # Se oye un 20 % más rápido, pero entre un fragmento y otro avanza como si no lo estuviera
    assert find({60: Hit(1, WEAK, 0, 1.2), 90: Hit(1, WEAK, 30, 1.2)}) == {}


@pytest.mark.parametrize("gap, accepted", [(90, True), (120, False)])
def test_how_far_apart_the_clips_can_be(gap, accepted):
    assert bool(find(playing(1, [60, 60 + gap], WEAK))) == accepted


def test_a_missed_clip_in_the_middle_is_the_same_song():
    assert find(playing(1, [60, 120])) == {60: 1, 90: 1, 120: 1}


def test_a_direct_hit_beats_a_song_that_only_spans_the_clip():
    assert find(playing(1, [60, 120, 180]), playing(2, [90], CLEAR_SCORE)) == {60: 1, 90: 2, 120: 1, 150: 1, 180: 1}


def test_in_a_mix_each_clip_is_of_the_clearest_song():
    leaving = playing(1, [0, 30, 60, 90], 0.5) | playing(1, [120, 150], 0.2)
    entering = playing(2, [120, 150, 180, 210], 0.4, starts_at=110)
    assert find(leaving, entering) == {0: 1, 30: 1, 60: 1, 90: 1, 120: 2, 150: 2, 180: 2, 210: 2}


@pytest.mark.parametrize("main, copy", [(1, 3), (4, 5), (6, 7), (8, 9)])
def test_copies_of_a_song_take_the_file_with_more_clips(main, copy):
    result = find(playing(main, [0, 30, 60, 90], 0.3), playing(copy, [60, 90, 120], 0.6, starts_at=20))
    assert set(result.values()) == {main}
    assert max(result) == 120


def test_copies_far_apart_are_different_plays():
    assert set(find(playing(1, [0, 30, 60]), playing(3, [300, 330])).values()) == {1, 3}


def test_the_same_file_found_at_two_speeds():
    twice = {position: [Hit(1, WEAK, position, 1.0), Hit(1, WEAK, position + 0.1, 1.01)] for position in (0, 30, 60)}
    assert find_songs(twice, TITLES) == {0: 1, 30: 1, 60: 1}


def test_a_song_played_twice():
    assert set(find(playing(1, [0, 30]), playing(1, [300, 330], starts_at=300))) == {0, 30, 300, 330}


def test_without_hits():
    assert find_songs({}, {}) == find_songs({0: [], 30: []}, {}) == {}
