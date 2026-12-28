import asyncio
import logging
import os
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from turnaround.archive import archive
from turnaround.bus import KafkaBus, MemoryBus
from turnaround.engine import Board
from turnaround.model import PLANS, TASKS, Event
from turnaround.simulator import make_events, make_flights, unreliable_delivery

log = logging.getLogger("turnaround")
SPEED = float(os.environ.get("SIM_MINUTES_PER_SECOND", "0.5"))
START = float(os.environ.get("SIM_START_MINUTE", "45"))
KAFKA = os.environ.get("KAFKA_BOOTSTRAP", "")
BUCKET = os.environ.get("ARCHIVE_BUCKET", "")
STATIC_DIR = os.environ.get("STATIC_DIR", "dashboard/dist")


class Simulation:
    def __init__(self) -> None:
        self.bus = KafkaBus(KAFKA) if KAFKA else MemoryBus()
        flights = make_flights()
        self.board = Board(flights)
        self.pending = unreliable_delivery(make_events(flights))
        self.began = time.monotonic()
        self.lock = asyncio.Lock()

    @property
    def now(self) -> float:
        return START + (time.monotonic() - self.began) * SPEED

    async def step(self) -> None:
        async with self.lock:
            while self.pending and self.pending[0][0] <= self.now:
                await self.bus.publish(self.pending.pop(0)[1])
            async for event in self.bus.poll():
                self.board.apply(event)

    @property
    def day_over(self) -> bool:
        return self.now > max(f.departure for f in self.board.flights.values()) + 30

    async def as_of(self, minute: float) -> tuple[Board, int]:
        """Rebuild the board from the log, using only what had happened by that minute."""
        past = Board(list(self.board.flights.values()))
        async with self.lock:
            async for event in self.bus.replay():
                if event.at <= minute:
                    past.apply(event)
        return past, past.stats.processed

    def disrupt(self, event: Event) -> None:
        """A delay pushes back the task and everything the crews report after it."""
        downstream = {event.task}
        for name, (_, needs) in TASKS.items():
            if downstream & set(needs):
                downstream.add(name)
        moved = []
        for at, item in self.pending:
            mine = item.flight == event.flight and item.task in downstream
            if mine and not (item.task == event.task and item.kind == "started"):
                item = Event(**(item.to_dict() | {"at": item.at + event.minutes}))
                at += event.minutes
            moved.append((at, item))
        self.pending = sorted(moved, key=lambda pair: pair[0])


async def start_day() -> Simulation:
    sim = Simulation()
    await sim.bus.start()
    await sim.step()
    return sim


async def run(app: FastAPI) -> None:
    """Process events continuously and begin a new day when the last flight has left."""
    while True:
        try:
            if app.state.sim.day_over:
                finished, app.state.sim = app.state.sim, await start_day()
                await finished.bus.stop()
            await app.state.sim.step()
        except Exception:
            log.exception("Processing failed")
        await asyncio.sleep(0.25)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.sim = await start_day()
    task = asyncio.create_task(run(app))
    yield
    task.cancel()
    await app.state.sim.bus.stop()


app = FastAPI(title="TurnaroundOS", version="1.0.0", lifespan=lifespan)


def flight_or_404(number: str) -> None:
    if number not in app.state.sim.board.flights:
        raise HTTPException(404, "unknown flight")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/history")
async def history(at: float) -> dict:
    sim = app.state.sim
    now = sim.now
    minute = min(max(at, 0.0), now)
    past, applied = await sim.as_of(minute)
    return {
        "at": round(minute, 1),
        "now": round(now, 1),
        "events_applied": applied,
        "flights": [past.view(n, minute) for n in past.flights],
    }


@app.get("/api/board")
async def board() -> dict:
    sim = app.state.sim
    now = sim.now
    return {
        "now": round(now, 1),
        "bus": sim.bus.name,
        "stats": sim.board.stats.__dict__,
        "flights": [sim.board.view(n, now) for n in sim.board.flights],
    }


@app.post("/api/flights/{number}/disrupt/{task}", status_code=202)
async def disrupt(number: str, task: str) -> dict[str, str]:
    flight_or_404(number)
    if task not in TASKS:
        raise HTTPException(404, "unknown task")
    sim = app.state.sim
    async with sim.lock:
        if sim.board.facts[number][task].completed is not None:
            raise HTTPException(409, "that task has already finished")
        event = Event(str(uuid.uuid4()), number, task, "delayed", sim.now, minutes=10)
        sim.disrupt(event)
        await sim.bus.publish(event)
    await sim.step()
    return {"status": "delayed"}


@app.post("/api/flights/{number}/plans/{plan}", status_code=202)
async def apply_plan(number: str, plan: str) -> dict[str, str]:
    flight_or_404(number)
    if plan not in PLANS:
        raise HTTPException(404, "unknown plan")
    sim = app.state.sim
    await sim.bus.publish(Event(str(uuid.uuid4()), number, "", "plan", sim.now, plan=plan))
    await sim.step()
    return {"status": "applied"}


@app.post("/api/replay")
async def replay() -> dict:
    """Rebuild state from the log, delivering everything twice, and compare."""
    sim = app.state.sim
    async with sim.lock:
        fresh = Board(list(sim.board.flights.values()))
        events = [event async for event in sim.bus.replay()]
        for event in [*reversed(events), *events]:
            fresh.apply(event)
        before, after = sim.board.fingerprint(), fresh.fingerprint()
    archived = None
    if BUCKET:
        key = f"logs/{int(time.time())}.jsonl"
        archived = await asyncio.to_thread(archive, events, BUCKET, key)
    return {
        "events": len(events),
        "duplicates_dropped": fresh.stats.duplicates,
        "live": before,
        "rebuilt": after,
        "match": before == after,
        "archived": archived,
    }


if Path(STATIC_DIR).is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="dashboard")
