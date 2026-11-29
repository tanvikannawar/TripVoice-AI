from fastapi.testclient import TestClient

from backend import main

client = TestClient(main.app)


def test_health_returns_healthy():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_plan_trip_rejects_zero_days():
    response = client.post(
        "/plan-trip",
        json={
            "source": "Pune",
            "destination": "Jaipur",
            "days": 0,
            "travellers": 2,
            "budget": 15000,
            "interests": ["heritage"],
        },
    )

    assert response.status_code == 422
    assert any(
        error["loc"] == ["body", "days"] and error["type"] == "greater_than"
        for error in response.json()["detail"]
    )


def test_plan_trip_accepts_one_day(monkeypatch):
    attractions = ["Jantar Mantar", "Jal Mahal", "City Palace"]

    monkeypatch.setattr(main, "get_real_places", lambda *_: attractions)
    monkeypatch.setattr(main, "get_place_metadata", lambda *_: [])
    monkeypatch.setattr(
        main, "recommend_places", lambda *args, **kwargs: attractions
    )

    response = client.post(
        "/plan-trip",
        json={
            "source": "Pune",
            "destination": "Jaipur",
            "days": 1,
            "travellers": 2,
            "budget": 15000,
            "interests": ["heritage"],
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert [day["day"] for day in result["itinerary"]] == [1]
    assert result["trip"]["estimated_daily_budget"] == 15000
    assert result["trip"]["budget_per_person"] == 7500


def test_plan_trip_requires_destination():
    response = client.post(
        "/plan-trip",
        json={
            "source": "Pune",
            "days": 2,
            "travellers": 2,
            "budget": 15000,
            "interests": ["heritage"],
        },
    )

    assert response.status_code == 422
    assert any(
        error["loc"] == ["body", "destination"] and error["type"] == "missing"
        for error in response.json()["detail"]
    )


def test_plan_trip_uses_attractions_when_no_recommendations_match(monkeypatch):
    attractions = ["Jantar Mantar", "Jal Mahal", "City Palace", "Hawa Mahal"]

    monkeypatch.setattr(main, "get_real_places", lambda *_: attractions)
    monkeypatch.setattr(main, "get_place_metadata", lambda *_: [])
    monkeypatch.setattr(main, "recommend_places", lambda *args, **kwargs: [])

    response = client.post(
        "/plan-trip",
        json={
            "source": "Pune",
            "destination": "Jaipur",
            "days": 2,
            "travellers": 2,
            "budget": 15000,
            "interests": ["heritage"],
        },
    )

    assert response.status_code == 200
    itinerary = response.json()["itinerary"]
    assert [day["day"] for day in itinerary] == [1, 2]
    assert itinerary[0]["plan"][:3] == [
        "Morning: Visit Jantar Mantar",
        "Afternoon: Visit Jal Mahal",
        "Evening: Visit City Palace",
    ]
    assert itinerary[1]["plan"][0] == "Morning: Visit Hawa Mahal"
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