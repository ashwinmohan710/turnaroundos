"""Order-independent event processing and departure prediction.

The state is a function of the *set* of events, so duplicates, late arrivals and replays all
converge on the same answer.
"""

import hashlib
import json
from dataclasses import dataclass, field

from turnaround.model import PLANS, TASKS, Event, Flight


@dataclass
class TaskFacts:
    started: float | None = None
    completed: float | None = None
    delays: dict[str, float] = field(default_factory=dict)  # event_id -> minutes


@dataclass
class Stats:
    processed: int = 0
    duplicates: int = 0
    late: int = 0


class Board:
    def __init__(self, flights: list[Flight]) -> None:
        self.flights = {f.number: f for f in flights}
        self.reset()

    def reset(self) -> None:
        self.seen: set[str] = set()
        self.facts = {n: {t: TaskFacts() for t in TASKS} for n in self.flights}
        self.plans: dict[str, set[str]] = {n: set() for n in self.flights}
        self.latest: dict[str, float] = {}
        self.stats = Stats()

    def apply(self, event: Event) -> bool:
        """Returns False when the event was ignored."""
        if event.flight not in self.flights or (event.kind != "plan" and event.task not in TASKS):
            return False
        if event.event_id in self.seen:
            self.stats.duplicates += 1
            return False
        self.seen.add(event.event_id)
        self.stats.processed += 1
        if event.at < self.latest.get(event.flight, event.at):
            self.stats.late += 1
        self.latest[event.flight] = max(event.at, self.latest.get(event.flight, event.at))

        if event.kind == "plan":
            if event.plan in PLANS:
                self.plans[event.flight].add(event.plan)
            return True
        facts = self.facts[event.flight][event.task]
        # Earliest report wins, which keeps the result independent of arrival order.
        if event.kind == "started":
            facts.started = event.at if facts.started is None else min(facts.started, event.at)
        elif event.kind == "completed":
            facts.completed = (
                event.at if facts.completed is None else min(facts.completed, event.at)
            )
        elif event.kind == "delayed":
            facts.delays[event.event_id] = event.minutes
        return True

    def duration(self, number: str, task: str, plans: set[str]) -> float:
        planned = TASKS[task][0]
        factor = 1.0
        for plan in plans:
            factor *= PLANS[plan][1].get(task, 1.0)
        return planned * factor + sum(self.facts[number][task].delays.values())

    def schedule(self, number: str, now: float, plans: set[str] | None = None) -> dict:
        """Forward pass over the dependency graph using actual times where known."""
        flight = self.flights[number]
        plans = self.plans[number] if plans is None else plans
        tasks: dict[str, dict] = {}
        for name, (_, needs) in TASKS.items():
            facts = self.facts[number][name]
            ready = max([flight.arrival, *(tasks[n]["end"] for n in needs)])
            if facts.completed is not None:
                end = facts.completed
                start = facts.started if facts.started is not None else ready
                status = "done"
            elif facts.started is not None:
                start = facts.started
                end = max(now, start + self.duration(number, name, plans))
                status = "active"
            else:
                start = max(ready, now)
                end = start + self.duration(number, name, plans)
                status = "waiting"
            tasks[name] = {
                "start": round(start, 1),
                "end": round(end, 1),
                "status": status,
                "delay": round(sum(facts.delays.values()), 1),
            }
        return tasks

    def critical_path(self, tasks: dict) -> list[str]:
        name = max(tasks, key=lambda t: tasks[t]["end"])
        path = [name]
        while TASKS[name][1]:
            name = max(TASKS[name][1], key=lambda t: tasks[t]["end"])
            path.append(name)
        return path[::-1]

    def view(self, number: str, now: float) -> dict:
        flight = self.flights[number]
        tasks = self.schedule(number, now)
        ready_at = max(t["end"] for t in tasks.values())
        done = all(t["status"] == "done" for t in tasks.values())
        late_by = max(0.0, ready_at - flight.departure)
        if now < flight.arrival:
            status = "inbound"
        elif done:
            status = "ready"
        elif late_by > 5:
            status = "delayed"
        elif late_by > 0:
            status = "at_risk"
        else:
            status = "on_time"
        options = []
        for key, (label, _) in PLANS.items():
            if key in self.plans[number]:
                continue
            alternative = self.schedule(number, now, self.plans[number] | {key})
            saved = ready_at - max(t["end"] for t in alternative.values())
            if saved >= 0.5:
                options.append({"plan": key, "label": label, "saves": round(saved, 1)})
        return {
            "number": number,
            "route": flight.route,
            "gate": flight.gate,
            "arrival": flight.arrival,
            "departure": flight.departure,
            "predicted": round(max(ready_at, flight.departure), 1),
            "late_by": round(late_by, 1),
            "status": status,
            "tasks": tasks,
            "critical": self.critical_path(tasks),
            "options": sorted(options, key=lambda o: -o["saves"]),
            "applied": [PLANS[p][0] for p in sorted(self.plans[number])],
        }

    def fingerprint(self) -> str:
        state = {
            n: {
                "plans": sorted(self.plans[n]),
                "tasks": {
                    t: [f.started, f.completed, sorted(f.delays.items())]
                    for t, f in self.facts[n].items()
                },
            }
            for n in sorted(self.flights)
        }
        return hashlib.sha256(json.dumps(state).encode()).hexdigest()[:12]
