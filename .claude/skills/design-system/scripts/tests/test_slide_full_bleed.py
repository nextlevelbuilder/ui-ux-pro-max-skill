"""Full-bleed recommendations must be strategic, non-consecutive, and capped."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from slide_search_core import should_use_full_bleed  # noqa: E402


@pytest.mark.parametrize("total", range(3, 25))
def test_full_bleed_positions_are_non_consecutive_and_capped(total):
    positions = [
        index for index in range(1, total + 1)
        if should_use_full_bleed(index, total, "hope")
    ]
    assert 1 <= len(positions) <= 3, (total, positions)
    assert all(b - a > 1 for a, b in zip(positions, positions[1:])), (total, positions)


@pytest.mark.parametrize("total", [3, 6, 9, 12])
def test_full_bleed_includes_first_and_last_slide(total):
    positions = [
        index for index in range(1, total + 1)
        if should_use_full_bleed(index, total, "hope")
    ]
    assert 1 in positions, (total, positions)
    assert total in positions, (total, positions)


@pytest.mark.parametrize("total", [6, 9, 12])
def test_full_bleed_includes_a_middle_position(total):
    positions = [
        index for index in range(1, total + 1)
        if should_use_full_bleed(index, total, "urgency")
    ]
    assert any(total // 4 <= index <= total * 3 // 4 for index in positions), (total, positions)


@pytest.mark.parametrize("emotion", ["clarity", "frustration", "relief"])
def test_only_high_emotion_beats_use_full_bleed(emotion):
    assert not any(
        should_use_full_bleed(index, 9, emotion) for index in range(1, 10)
    )


def test_short_decks_never_use_full_bleed():
    assert not any(
        should_use_full_bleed(index, 2, "hope") for index in range(1, 3)
    )
