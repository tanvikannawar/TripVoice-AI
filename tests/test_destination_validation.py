from fastapi.testclient import TestClient

from backend import main


client = TestClient(main.app)


def test_plan_trip_rejects_whitespace_destination(monkeypatch):
    monkeypatch.setattr(main, "get_real_places", lambda *_: [])
    monkeypatch.setattr(main, "get_place_metadata", lambda *_: [])
    monkeypatch.setattr(main, "recommend_places", lambda *args, **kwargs: [])

    response = client.post(
        "/plan-trip",
        json={
            "source": "Pune",
            "destination": "   ",
            "days": 1,
            "travellers": 2,
            "budget": 15000,
            "interests": ["heritage"],
        },
    )

    assert response.status_code == 422
    assert any(
        error["loc"] == ["body", "destination"]
        for error in response.json()["detail"]
    )