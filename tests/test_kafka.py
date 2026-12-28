import asyncio
import os
import uuid

import pytest

from turnaround.bus import KafkaBus
from turnaround.engine import Board
from turnaround.simulator import make_events, make_flights

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_KAFKA"), reason="needs a Kafka broker")


def test_replay_and_deduplication_across_10000_events_through_kafka():
    async def scenario():
        flights = make_flights(count=600)
        events = make_events(flights)
        assert len(events) >= 10_000
        bus = KafkaBus(os.environ["TEST_KAFKA"], f"test-{uuid.uuid4().hex}")
        await bus.start()
        try:
            for event in [*events, *events[:500]]:
                await bus.publish(event)
            live = Board(flights)
            while live.stats.processed + live.stats.duplicates < len(events) + 500:
                async for event in bus.poll():
                    live.apply(event)
            rebuilt = Board(flights)
            async for event in bus.replay():
                rebuilt.apply(event)
        finally:
            await bus.stop()
        assert rebuilt.fingerprint() == live.fingerprint()
        assert live.stats.duplicates == 500

    asyncio.run(asyncio.wait_for(scenario(), 240))
