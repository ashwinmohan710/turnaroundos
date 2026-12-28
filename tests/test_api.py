from fastapi.testclient import TestClient

from turnaround.app import app


def test_disrupt_apply_plan_and_replay():
    with TestClient(app) as client:
        flights = client.get("/api/board").json()["flights"]
        target = next(f["number"] for f in flights if f["tasks"]["boarding"]["status"] == "waiting")
        assert client.post(f"/api/flights/{target}/disrupt/boarding").status_code == 202
        assert client.post(f"/api/flights/{target}/plans/dual_door").status_code == 202
        assert client.post("/api/replay").json()["match"]
        assert client.post("/api/flights/NOPE/plans/dual_door").status_code == 404


def test_rewind_rebuilds_the_past_from_the_log():
    with TestClient(app) as client:
        live = client.get("/api/board").json()
        early = client.get("/api/history", params={"at": 10}).json()
        latest = client.get("/api/history", params={"at": 10_000}).json()
        assert early["at"] == 10
        assert early["events_applied"] < latest["events_applied"]
        assert latest["at"] >= live["now"]
        first = early["flights"][0]
        assert any(task["status"] != "done" for task in first["tasks"].values())
        assert client.get("/api/history", params={"at": -5}).json()["at"] == 0
        assert client.get("/api/history", params={"at": "soon"}).status_code == 422


def test_rewind_shows_the_board_before_a_delay_happened():
    with TestClient(app) as client:
        flights = client.get("/api/board").json()["flights"]
        target = next(f["number"] for f in flights if f["tasks"]["boarding"]["status"] == "waiting")
        before = client.get("/api/board").json()["now"] - 0.2
        assert client.post(f"/api/flights/{target}/disrupt/boarding").status_code == 202
        past = client.get("/api/history", params={"at": before}).json()["flights"]
        assert next(f for f in past if f["number"] == target)["tasks"]["boarding"]["delay"] == 0


def test_stands_are_never_double_booked_by_the_schedule():
    with TestClient(app) as client:
        flights = client.get("/api/board").json()["flights"]
        for stand in {f["gate"] for f in flights}:
            mine = sorted((f for f in flights if f["gate"] == stand), key=lambda f: f["arrival"])
            assert all(a["departure"] < b["arrival"] for a, b in zip(mine, mine[1:], strict=False))
