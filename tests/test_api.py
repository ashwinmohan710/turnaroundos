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
