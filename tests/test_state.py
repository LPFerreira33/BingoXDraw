"""Tests for the thread-safe GameState wrapper."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from bingo_xdraw.state import GameState


def test_snapshot_initially_empty():
    state = GameState()
    snap = state.snapshot()
    assert snap["last_withdrawn"] is None
    assert snap["withdrawn_numbers"] == []
    assert snap["bingo_numbers"] == []
    assert snap["available_count"] == 0
    assert snap["withdrawn_count"] == 0
    assert snap["total_count"] == 0


def test_withdraw_updates_last_and_counts():
    state = GameState([1, 2, 3], [])
    withdrawn = state.withdraw()
    assert withdrawn in {1, 2, 3}
    snap = state.snapshot()
    assert snap["last_withdrawn"] == withdrawn
    assert snap["withdrawn_numbers"] == [withdrawn]
    assert snap["available_count"] == 2
    assert snap["withdrawn_count"] == 1
    assert snap["total_count"] == 3


def test_cancel_rolls_back_last():
    state = GameState([1], [])
    assert state.withdraw() == 1
    assert state.snapshot()["last_withdrawn"] == 1
    assert state.cancel_withdraw() == 1
    snap = state.snapshot()
    assert snap["last_withdrawn"] is None
    assert snap["bingo_numbers"] == [1]
    assert state.cancel_withdraw() is None


def test_add_number_and_duplicates():
    state = GameState([1, 3], [])
    success, _ = state.add_number(2)
    assert success
    assert state.bingo_numbers == [1, 2, 3]
    success, _ = state.add_number(2)
    assert not success
    assert state.snapshot()["total_count"] == 3


def test_reset_replaces_pool_and_clears_history():
    state = GameState([1, 2, 3], [3])
    state.reset(5)
    snap = state.snapshot()
    assert snap["bingo_numbers"] == [1, 2, 3, 4, 5]
    assert snap["withdrawn_numbers"] == []
    assert snap["last_withdrawn"] is None


def test_snapshot_returns_copies():
    state = GameState([1, 2], [])
    snap = state.snapshot()
    snap["bingo_numbers"].append(999)
    snap["withdrawn_numbers"].append(999)
    assert state.bingo_numbers == [1, 2]
    assert state.withdrawn_numbers == []
