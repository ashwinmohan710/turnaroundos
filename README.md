# TurnaroundOS

Tracks aircraft turnarounds from live ground-crew events, predicts departure times from the task
dependency graph and compares recovery actions when a flight starts to slip.

![A delayed turnaround with its critical path](docs/board.png)

## How it works

- Crew events are published to Kafka, keyed by flight
- State depends only on the set of events, so duplicates, late arrivals and replays converge
- A forward pass over the task graph gives the predicted departure and the critical path
- Recovery options are re-simulated and ranked by minutes saved
- "Replay event log" rebuilds state from Kafka, delivered twice and out of order, and compares

Tests cover replay, deduplication and late updates across more than 10,000 events.

## Stack

Python, FastAPI, Kafka, React, TypeScript, Docker, Terraform, AWS (EC2, S3, IAM), GitHub Actions.

## Run it

With Docker (includes Kafka):

```bash
docker compose up --build
```

Open http://localhost:8000.

Without Docker, using an in-memory log instead of Kafka:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
(cd dashboard && npm ci && npm run build)
uvicorn turnaround.app:app --port 8093
```

## Test

```bash
pytest
TEST_KAFKA=localhost:9092 pytest tests/test_kafka.py
```

## AWS

`infra/terraform` describes a single-host deployment with the event log archived to S3. It has been
validated but not yet deployed.
