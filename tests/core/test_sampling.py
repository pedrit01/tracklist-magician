import pytest

from src.core.models import EntryKind, TracklistEntry
from src.core.sampling import (
    CLIP_SECONDS, SPEEDS, Precision, SetTooShortError, first_pass, max_requests, second_pass, speeds_from,
)

HOUR = 3600


def gap(start, end):
    return TracklistEntry(kind=EntryKind.UNIDENTIFIED, position=start, end=end)


@pytest.mark.parametrize("precision, clips", [
    (Precision.FAST, 120), (Precision.NORMAL, 240), (Precision.THOROUGH, 480),
])
def test_two_hour_set(precision, clips):
    assert len(first_pass(2 * HOUR, precision)) == clips


def test_positions_follow_the_interval():
    assert first_pass(120, Precision.NORMAL) == [0, 30, 60, 90]


def test_last_clip_is_moved_back_to_fit():
    assert first_pass(95, Precision.NORMAL) == [0, 30, 60, 83]


@pytest.mark.parametrize("precision", list(Precision))
def test_every_clip_fits_whatever_the_duration(precision):
    for tenths in range(120, 2000):
        duration = tenths / 10
        positions = first_pass(duration, precision)
        assert positions == sorted(set(positions))
        assert positions[0] == 0
        assert positions[-1] + CLIP_SECONDS <= duration


def test_too_short():
    assert first_pass(12, Precision.NORMAL) == [0]
    with pytest.raises(SetTooShortError):
        first_pass(11.9, Precision.NORMAL)


def test_second_pass_tries_the_middle_of_the_gaps():
    tried = [0, 30, 60, 90, 120, 150, 180]
    # La última canción antes del hueco acaba en 42 y la siguiente empieza en 150
    assert second_pass(tried, [gap(42, 150)]) == [45, 75, 105, 135]


def test_second_pass_skips_clips_that_overlap_a_recognized_one():
    # Cada 15 segundos, el punto medio junto a una canción se solapa con ella
    assert second_pass([0, 15, 30, 45, 60], [gap(12, 45)]) == [22]


def test_second_pass_without_gaps():
    track = TracklistEntry(kind=EntryKind.TRACK, position=0, end=120, title="A")
    assert second_pass([0, 30, 60, 90], [track]) == []


def test_max_requests_covers_both_passes():
    assert len(first_pass(HOUR, Precision.NORMAL)) == 120
    assert max_requests(HOUR, Precision.NORMAL) == 240
    everything = first_pass(HOUR, Precision.NORMAL)
    assert len(everything) + len(second_pass(everything, [gap(0, HOUR)])) <= 240


def test_max_requests_counts_every_speed():
    # Tres velocidades en cada fragmento y una en cada punto medio
    assert max_requests(HOUR, Precision.NORMAL, speeds=len(SPEEDS)) == 480


def test_speeds_start_with_the_last_that_worked():
    assert speeds_from(1.0) == (1.0, 0.94, 0.88)
    assert speeds_from(0.94) == (0.94, 1.0, 0.88)
    assert speeds_from(0.88) == (0.88, 1.0, 0.94)
