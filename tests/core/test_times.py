import pytest

from src.core.times import format_time


@pytest.mark.parametrize("seconds, text", [(0, "00:00"), (270, "04:30"), (3599, "59:59"), (3600, "1:00:00"),
                                           (3720, "1:02:00"), (36005, "10:00:05")])
def test_format_time(seconds, text):
    assert format_time(seconds) == text
