"""Builds a day of flights and the events their ground crews would report."""

import random

from turnaround.model import TASKS, Event, Flight

ROUTES = ["DFW-DEN", "DFW-ORD", "DFW-SEA", "DFW-ATL", "DFW-BOS", "DFW-PHX", "DFW-LAS", "DFW-MCO"]


STANDS = 8


def make_flights(count: int = 40, seed: int = 7, spacing: float = 9) -> list[Flight]:
    rng = random.Random(seed)
    flights = []
    for i in range(count):
        arrival = i * spacing + rng.randint(0, 4)
        flights.append(
            Flight(
                f"TO{214 + i * 13}",
                rng.choice(ROUTES),
                f"A{i % STANDS + 1}",  # stands rotate, so each is free again in time
                arrival,
                arrival + rng.randint(48, 56),
            )
        )
    return flights


def make_events(flights: list[Flight], seed: int = 7, delay_rate: float = 0.12) -> list[Event]:
    rng = random.Random(seed)
    events: list[Event] = []
    for flight in flights:
        ends: dict[str, float] = {}
        for task, (planned, needs) in TASKS.items():
            start = max([flight.arrival, *(ends[n] for n in needs)]) + rng.uniform(0, 1.5)
            length = planned * rng.uniform(0.85, 1.05)
            key = f"{flight.number}:{task}"
            events.append(Event(f"{key}:started", flight.number, task, "started", round(start, 2)))
            if rng.random() < delay_rate:
                extra = float(rng.randint(3, 12))
                length += extra
                at = round(start + 1, 2)
                events.append(
                    Event(f"{key}:delayed", flight.number, task, "delayed", at, minutes=extra)
                )
            ends[task] = start + length
            done = round(ends[task], 2)
            events.append(Event(f"{key}:completed", flight.number, task, "completed", done))
    return sorted(events, key=lambda e: e.at)


def unreliable_delivery(events: list[Event], seed: int = 7, rate: float = 0.06) -> list[tuple]:
    """(deliver_at, event) pairs with some duplicated and some delivered late."""
    rng = random.Random(seed)
    delivery = []
    for event in events:
        late = rng.uniform(3, 8) if rng.random() < rate else 0
        delivery.append((event.at + late, event))
        if rng.random() < rate:
            delivery.append((event.at + rng.uniform(1, 6), event))
    return sorted(delivery, key=lambda pair: pair[0])
