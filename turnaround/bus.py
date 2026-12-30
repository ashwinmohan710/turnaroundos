"""Event log: Kafka in deployments, an in-memory log for running without a broker."""

import json
import uuid
from collections.abc import AsyncIterator

from turnaround.model import Event

TOPIC = "turnaround-events"


class MemoryBus:
    name = "in-memory log"

    def __init__(self) -> None:
        self.log: list[Event] = []
        self.offset = 0

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def publish(self, event: Event) -> None:
        self.log.append(event)

    async def poll(self) -> AsyncIterator[Event]:
        while self.offset < len(self.log):
            self.offset += 1
            yield self.log[self.offset - 1]

    async def replay(self) -> AsyncIterator[Event]:
        for event in self.log[: self.offset]:
            yield event


class KafkaBus:
    name = "Kafka"

    def __init__(self, servers: str, topic: str = TOPIC) -> None:
        self.servers = servers
        # A fresh topic per process keeps the log in step with the simulation clock.
        self.temporary = topic == TOPIC
        self.topic = f"{topic}-{uuid.uuid4().hex[:8]}" if self.temporary else topic
        self.published = 0
        self.consumed = 0

    async def start(self) -> None:
        from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, TopicPartition
        from aiokafka.admin import AIOKafkaAdminClient, NewTopic

        admin = AIOKafkaAdminClient(bootstrap_servers=self.servers)
        await admin.start()
        try:
            await admin.create_topics([NewTopic(self.topic, 1, 1)])
        finally:
            await admin.close()
        self.partition = TopicPartition(self.topic, 0)
        self.producer = AIOKafkaProducer(bootstrap_servers=self.servers, enable_idempotence=True)
        await self.producer.start()
        self.consumer = AIOKafkaConsumer(bootstrap_servers=self.servers, enable_auto_commit=False)
        await self.consumer.start()
        self.consumer.assign([self.partition])
        await self.consumer.seek_to_beginning(self.partition)

    async def stop(self) -> None:
        await self.consumer.stop()
        await self.producer.stop()
        if self.temporary:
            await self.delete_topic()

    async def delete_topic(self) -> None:
        """Each simulated day has its own topic. Remove it so a long-running broker stays small."""
        from aiokafka.admin import AIOKafkaAdminClient

        admin = AIOKafkaAdminClient(bootstrap_servers=self.servers)
        await admin.start()
        try:
            await admin.delete_topics([self.topic])
        finally:
            await admin.close()

    async def publish(self, event: Event) -> None:
        payload = json.dumps(event.to_dict()).encode()
        await self.producer.send_and_wait(self.topic, payload, key=event.flight.encode())
        self.published += 1

    async def poll(self) -> AsyncIterator[Event]:
        batches = await self.consumer.getmany(timeout_ms=100)
        for messages in batches.values():
            for message in messages:
                self.consumed = message.offset + 1
                yield Event(**json.loads(message.value))

    async def replay(self) -> AsyncIterator[Event]:
        end = self.consumed
        await self.consumer.seek_to_beginning(self.partition)
        position = 0
        while position < end:
            batches = await self.consumer.getmany(timeout_ms=1000)
            for messages in batches.values():
                for message in messages:
                    position = message.offset + 1
                    if message.offset < end:
                        yield Event(**json.loads(message.value))
        self.consumer.seek(self.partition, end)
