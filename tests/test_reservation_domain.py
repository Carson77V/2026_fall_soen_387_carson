"""Domain rules test without Flask or database setup."""
import pytest
from app.domain.reservations import CapacityExceeded, InvalidPlayerCount, ensure_capacity, remaining_capacity, can_manage_reservation

def test_capacity():
    assert ensure_capacity(4, 2, 2) == 2
    with pytest.raises(CapacityExceeded): ensure_capacity(4, 3, 2)
    assert remaining_capacity(4, 5) == 0

def test_player_validation():
    with pytest.raises(InvalidPlayerCount): ensure_capacity(4, 0, 5)

def test_access_rule():
    assert can_manage_reservation(1, 1, "golfer")
    assert can_manage_reservation(1, 2, "admin")
    assert not can_manage_reservation(1, 2, "golfer")
