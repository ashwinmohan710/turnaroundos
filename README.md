# TurnaroundOS

Tracks aircraft turnarounds from live ground-crew events, predicts departure times from the task
dependency graph and compares recovery actions when a flight starts to slip.

![Gate map with a delayed turnaround and its critical path](docs/apron.png)

## How it works

- A top-down gate map shows each ground vehicle moving to its aircraft as tasks start and finish
- A time slider rewinds the day by replaying the event log up to that minute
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

`infra/terraform` provisions one EC2 instance behind CloudFront, an ECR repository, an S3 bucket for
replayed event logs and scoped IAM roles. The app and a Kafka broker run on the instance with
`deploy/compose.aws.yml`.

The project is not currently hosted. It was deployed to AWS with this Terraform, then torn down to
save credits.

The `Deploy` workflow (tests, image build, push to ECR and a rollout through Systems Manager, with
GitHub signing in through OIDC) is included but disabled, so pushes to `main` do not deploy.
