"""The turnaround as a dependency graph. Times are minutes on the simulation clock."""

from dataclasses import asdict, dataclass

# task: (planned minutes, tasks that must finish first)
TASKS: dict[str, tuple[int, tuple[str, ...]]] = {
    "deboarding": (10, ()),
    "unload_bags": (12, ()),
    "cleaning": (12, ("deboarding",)),
    "catering": (11, ("deboarding",)),
    "fueling": (18, ("deboarding",)),
    "crew_ready": (6, ()),
    "load_bags": (15, ("unload_bags",)),
    "boarding": (20, ("cleaning", "catering", "fueling", "crew_ready")),
}

PLANS: dict[str, tuple[str, dict[str, float]]] = {
    "fuel_truck": ("Send a second fuel truck", {"fueling": 0.6}),
    "cleaners": ("Add a cleaning crew", {"cleaning": 0.55}),
    "ramp_team": ("Add a baggage team", {"unload_bags": 0.65, "load_bags": 0.65}),
    "dual_door": ("Board through two doors", {"boarding": 0.7}),
}


@dataclass(frozen=True)
class Event:
    event_id: str
    flight: str
    task: str
    kind: str  # started | completed | delayed | plan
    at: float  # when it happened, not when it arrived
    minutes: float = 0.0  # extra minutes for delayed
    plan: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Flight:
    number: str
    route: str
    gate: str
    arrival: float
    departure: float
