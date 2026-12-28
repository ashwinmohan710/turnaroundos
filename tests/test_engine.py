import random

import pytest

from turnaround.engine import Board
from turnaround.model import Event, Flight
from turnaround.simulator import make_events, make_flights

FLIGHT = Flight("TO1", "DFW-DEN", "A1", 0, 50)


def test_replay_dedup_and_late_updates_across_10000_events():
    flights = make_flights(count=500)
    events = make_events(flights)
    assert len(events) >= 8000
    ordered = Board(flights)
    for event in events:
        ordered.apply(event)

    rng = random.Random(1)
    messy = events + rng.sample(events, 3000)
    rng.shuffle(messy)
    assert len(messy) >= 10_000
    shuffled = Board(flights)
    for event in messy:
        shuffled.apply(event)

    assert shuffled.fingerprint() == ordered.fingerprint()
    assert shuffled.stats.duplicates == 3000
    assert shuffled.stats.late > 0


def test_departure_follows_the_critical_path():
    board = Board([FLIGHT])
    view = board.view("TO1", 0)
    assert view["critical"] == ["deboarding", "fueling", "boarding"]
    assert view["predicted"] == 50 and view["status"] == "on_time"


def test_delay_moves_departure_and_recovery_plan_wins_time_back():
    board = Board([FLIGHT])
    board.apply(Event("d", "TO1", "fueling", "delayed", 5, minutes=10))
    view = board.view("TO1", 0)
    assert view["status"] == "delayed" and view["late_by"] == 8
    assert view["options"][0]["plan"] == "fuel_truck"
    board.apply(Event("p", "TO1", "", "plan", 6, plan="fuel_truck"))
    assert board.view("TO1", 0)["late_by"] < 8


def test_late_start_report_does_not_undo_completion():
    board = Board([FLIGHT])
    board.apply(Event("c", "TO1", "deboarding", "completed", 9))
    board.apply(Event("s", "TO1", "deboarding", "started", 1))
    assert board.view("TO1", 10)["tasks"]["deboarding"]["status"] == "done"


@pytest.mark.parametrize(
    "event",
    [Event("x", "ZZ9", "fueling", "started", 1), Event("y", "TO1", "painting", "started", 1)],
)
def test_unknown_events_are_ignored(event):
    assert not Board([FLIGHT]).apply(event)
